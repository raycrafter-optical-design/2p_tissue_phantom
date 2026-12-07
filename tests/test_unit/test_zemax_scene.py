"""The scene builder's logic (parameters by header, model glass, HG scatter) on fake OpticStudio objects."""

from types import SimpleNamespace

import pytest

from phantom_tools.zemax import scatter_scene as scene
from phantom_tools.zemax.zemax_session import Run, anonymise_path, enum_member, scrub


class Cell:
    def __init__(self, header):
        self.Header = header
        self.DoubleValue = 0.0
        self.IntegerValue = 0

    Value = property(lambda self: str(self.DoubleValue))


class Row:
    ObjectNumber = 3

    def __init__(self, headers):
        self.cells = {f"Par{i}": Cell(h) for i, h in enumerate(headers, start=1)}

    def GetObjectCell(self, column):
        if column not in self.cells:
            raise IndexError(column)
        return self.cells[column]


ZOS = SimpleNamespace(
    ZOSAPI=SimpleNamespace(
        Editors=SimpleNamespace(
            NCE=SimpleNamespace(
                ObjectColumn=SimpleNamespace(**{f"Par{i}": f"Par{i}" for i in range(1, 60)})
            )
        )
    )
)


def make_run():
    return Run(ZOS, SimpleNamespace(), None, {})


def test_headers_are_normalised():
    assert scene.normalise("# X Pixels") == "xpixels"
    assert scene.normalise("Power(Watts)") == "powerwatts"
    assert scene.normalise("X1 Half Width") == "x1halfwidth"


def test_parameters_are_set_by_header_not_by_position():
    row = Row(["Z Length", "X1 Half Width", "# X Pixels"])
    found = scene.set_parameters(
        ZOS,
        make_run(),
        row,
        [
            (("x1halfwidth",), 5.0, 1, "double"),
            (("zlength",), 10.0, 3, "double"),
            (("xpixels",), 1, 4, "int"),
        ],
    )
    assert found == {"x1halfwidth": 5.0, "zlength": 10.0, "xpixels": 1.0}
    assert row.cells["Par2"].DoubleValue == 5.0 and row.cells["Par1"].DoubleValue == 10.0


def test_a_missing_header_stops_the_scene_unless_the_guess_is_accepted():
    row = Row(["Something", "Else"])
    with pytest.raises(RuntimeError, match="would be a guess"):
        scene.set_parameters(ZOS, make_run(), row, [(("x1halfwidth",), 5.0, 2, "double")])
    run = make_run()
    run.settings["accept_unverified"] = True
    scene.set_parameters(ZOS, run, row, [(("x1halfwidth",), 5.0, 2, "double")])
    assert row.cells["Par2"].DoubleValue == 5.0
    assert run.warnings and "assumed" in run.warnings[0]


def test_a_value_that_does_not_read_back_stops_the_scene():
    class Stubborn(Cell):
        DoubleValue = property(lambda self: 1.0, lambda self, value: None)

    row = Row(["X Half Width"])
    row.cells["Par1"] = Stubborn("X Half Width")
    with pytest.raises(RuntimeError, match="reads back"):
        scene.set_parameters(ZOS, make_run(), row, [(("xhalfwidth",), 5.0, 1, "double")])


def test_hg_parameter_roles_from_names():
    assert scene.hg_parameter_roles(["Transmission", "g"]) == {0: "transmission", 1: "g"}
    assert scene.hg_parameter_roles(["Anisotropy"]) == {0: "g"}
    assert scene.hg_parameter_roles(["Foo", "Bar"]) == {}


class FakeDll:
    NumberOfParameters = 2
    MeanPathRequired = True
    AngleRequired = False

    def __init__(self, base=1):
        self.base, self.values, self.MeanPath, self.DLL = base, {}, 0.0, ""

    def GetAvailableDLLs(self):
        return ["Other.dll", "Henyey-Greenstein-bulk.dll"]

    def GetParameterName(self, index):
        names = {self.base: "Transmission", self.base + 1: "g"}
        if index not in names:
            raise IndexError(index)
        return names[index]

    def SetParameterValue(self, index, value):
        self.values[index] = value
        return True

    def GetParameterValue(self, index):
        return self.values.get(index, 0.0)


def fake_volume_row(dll):
    kinds = SimpleNamespace(DLLDefinedScattering="DLL")
    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(
            Editors=SimpleNamespace(NCE=SimpleNamespace(VolumePhysicsModelType=kinds))
        )
    )
    data = SimpleNamespace(
        IsVolumePhysicsAvailable=True,
        Model=None,
        ModelSettings=SimpleNamespace(_S_DLLDefinedScattering=dll),
    )
    return zos, SimpleNamespace(ObjectNumber=1, VolumePhysicsData=data)


@pytest.mark.parametrize("base", [0, 1])
def test_hg_scatter_is_set_and_read_back_whichever_index_the_dll_starts_at(base):
    dll = FakeDll(base)
    zos, row = fake_volume_row(dll)
    found = scene.set_hg_scatter(zos, make_run(), row, mean_path_mm=0.09790, anisotropy=0.9254)
    assert found["dll"] == "Henyey-Greenstein-bulk.dll" and found["parameter_index_base"] == base
    assert found["parameters"] == {"Transmission": 1.0, "g": 0.9254}
    assert dll.MeanPath == 0.0979


def test_hg_scatter_without_a_hg_dll_is_an_error():
    dll = FakeDll()
    dll.GetAvailableDLLs = lambda: ["Other.dll"]
    zos, row = fake_volume_row(dll)
    with pytest.raises(RuntimeError, match="no Henyey-Greenstein"):
        scene.set_hg_scatter(zos, make_run(), row, 0.1, 0.9)


def test_model_glass_nd_is_adjusted_until_the_index_at_520_nm_is_right():
    # a glass whose index at 520 nm is nd + 0.0025 (dispersion)
    state = {"nd": None}

    class Model:
        def __setattr__(self, name, value):
            if name == "IndexNd":
                state["nd"] = value

    class Cell:
        def CreateSolveType(self, kind):
            return SimpleNamespace(_S_MaterialModel=Model())

        def SetSolveData(self, solve):
            pass

    oss = SimpleNamespace(
        update_status=lambda: None,
        NCE=SimpleNamespace(GetIndex=lambda number, count: (count, [state["nd"] + 0.0025])),
    )
    run = Run(None, oss, None, {})
    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(
            Editors=SimpleNamespace(SolveType=SimpleNamespace(MaterialModel="MaterialModel"))
        )
    )
    row = SimpleNamespace(ObjectNumber=1, MaterialCell=Cell())
    found = scene.set_model_glass(zos, run, row, 1.335)
    assert found["nd"] == pytest.approx(1.3325, abs=1e-5)
    assert found["index_at_system_wavelength"] == pytest.approx(1.335, abs=2e-6)
    assert not run.warnings


def test_model_glass_stops_when_the_index_cannot_be_read_unless_accepted():
    class Cell:
        def CreateSolveType(self, kind):
            return SimpleNamespace(_S_MaterialModel=SimpleNamespace())

        def SetSolveData(self, solve):
            pass

    def refuse(number, count):
        raise TypeError("array out argument")

    oss = SimpleNamespace(update_status=lambda: None, NCE=SimpleNamespace(GetIndex=refuse))
    run = Run(None, oss, None, {})
    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(
            Editors=SimpleNamespace(SolveType=SimpleNamespace(MaterialModel="MaterialModel"))
        )
    )
    row = SimpleNamespace(ObjectNumber=1, MaterialCell=Cell())
    with pytest.raises(RuntimeError, match="NOT verified"):
        scene.set_model_glass(zos, run, row, 1.335)
    run.settings["accept_unverified"] = True
    found = scene.set_model_glass(zos, run, row, 1.335)
    assert found["index_at_system_wavelength"] is None
    assert "NOT verified" in run.warnings[0]


def test_session_helpers():
    assert anonymise_path("C:\\Users\\rob\\Documents\\Zemax") == "<home>\\Documents\\Zemax"
    assert scrub("saved to /Users/jo/x and /home/ann/y") == "saved to <home>/x and <home>/y"
    assert enum_member(SimpleNamespace(None_=7), "None", "None_") == 7
    with pytest.raises(AttributeError):
        enum_member(SimpleNamespace(), "None")


def test_hg_parameter_base_that_cannot_be_told_from_the_names_must_be_given():
    class Anywhere(FakeDll):
        def GetParameterName(self, index):
            return "Transmission" if index % 2 == 0 else "g"

    dll = Anywhere()
    zos, row = fake_volume_row(dll)
    with pytest.raises(RuntimeError, match="--hg-parameter-base"):
        scene.set_hg_scatter(zos, make_run(), row, 0.1, 0.9)
    found = scene.set_hg_scatter(zos, make_run(), row, 0.1, 0.9, index_base=0)
    assert found["parameter_index_base"] == 0


def test_an_hg_parameter_left_at_its_default_stops_the_scene():
    class Three(FakeDll):
        NumberOfParameters = 3

        def GetParameterName(self, index):
            return {1: "Transmission", 2: "g", 3: "Mystery"}[index]

    zos, row = fake_volume_row(Three())
    with pytest.raises(RuntimeError, match="defaults"):
        scene.set_hg_scatter(zos, make_run(), row, 0.1, 0.9)


class FakeFaces:
    """A volume's coat/scatter data with faces numbered from 1."""

    def __init__(self, count=6):
        self.NumberOfFaces = count
        self.faces = {
            i: SimpleNamespace(FaceName=f"Face {i}", FaceIs="ObjectDefault")
            for i in range(1, count + 1)
        }

    def GetFaceData(self, i):
        if i not in self.faces:
            raise IndexError(i)
        return self.faces[i]


def test_every_tissue_face_but_the_top_is_made_absorbing():
    class Absorbing:
        def __str__(self):
            return "Absorbing"

    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(
            Editors=SimpleNamespace(
                NCE=SimpleNamespace(FaceIsType=SimpleNamespace(Absorbing=Absorbing()))
            )
        )
    )
    coat = FakeFaces()
    report = scene.set_tissue_faces(zos, SimpleNamespace(CoatScatterData=coat), open_face=3)
    assert [r["face_is"] for r in report] == [
        "Absorbing" if r["face"] != 3 else "ObjectDefault" for r in report
    ]
    assert [r["face"] for r in report] == [1, 2, 3, 4, 5, 6]


class GeometryFake:
    """Records what build_scene does, with the editor replaced by simple objects."""

    def __init__(self):
        self.rows = {}
        self.parameters = {}
        nce = SimpleNamespace(NumberOfObjects=0)
        nce.AddObject = lambda: setattr(nce, "NumberOfObjects", nce.NumberOfObjects + 1)
        nce.DeleteRowAt = lambda n: setattr(nce, "NumberOfObjects", nce.NumberOfObjects - 1)
        self.oss = SimpleNamespace(
            NCE=nce,
            new=lambda saveifneeded=False: None,
            make_nonsequential=lambda: None,
            update_status=lambda: None,
        )
        self.faces_called_with = []

    def make_row(self, zos, oss, number, type_name):
        row = SimpleNamespace(ObjectNumber=number, TypeName=type_name, Material="")
        self.rows[number] = row
        return row

    def set_parameters(self, zos, run, row, wanted):
        found = {names[0]: value for names, value, _, _ in wanted}
        self.parameters[row.ObjectNumber] = found
        return found


@pytest.fixture
def geometry(monkeypatch):
    fake = GeometryFake()
    monkeypatch.setattr(scene, "make_row", fake.make_row)
    monkeypatch.setattr(scene, "set_parameters", fake.set_parameters)
    monkeypatch.setattr(scene, "set_system", lambda *a, **k: {})
    monkeypatch.setattr(scene, "set_model_glass", lambda zos, run, row, index, **k: {"n": index})
    monkeypatch.setattr(scene, "set_hg_scatter", lambda *a, **k: {})
    monkeypatch.setattr(scene, "set_source", lambda *a, **k: {})
    monkeypatch.setattr(scene, "read_index", lambda oss, number: 1.52016)

    def faces(zos, row, open_face):
        fake.faces_called_with.append(open_face)
        return []

    monkeypatch.setattr(scene, "set_tissue_faces", faces)
    return fake


def build(geometry, depth_um=400, **changes):
    run = SimpleNamespace(oss=geometry.oss, settings={}, warn=lambda m: None)
    options = dict(
        scattering_length_um=97.9,
        depth_um=depth_um,
        ray_count=1000,
        water_index=1.33588,
        top_face=5,
    )
    options.update(changes)
    return scene.build_scene(None, run, **options)


def test_build_scene_puts_the_layers_detector_and_source_where_the_plan_says(geometry):
    from phantom_tools.zemax import scatter_layout as layout

    description = build(geometry, depth_um=400)
    rows, parameters = geometry.rows, geometry.parameters
    # tissue z from -10 mm to 0, coverslip 0 to 0.1, water from 0.1 mm
    assert (rows[1].ZPosition, parameters[1]["zlength"]) == (-10.0, 10.0)
    assert (rows[2].ZPosition, parameters[2]["zlength"]) == (0.0, 0.1)
    assert (rows[3].ZPosition, parameters[3]["zlength"]) == (0.1, layout.WATER_THICKNESS_MM)
    assert rows[2].Material == layout.COVERSLIP_GLASS
    # the detector sits in the water, above the coverslip, and absorbs
    assert rows[4].ZPosition == pytest.approx(0.1 + layout.DETECTOR_STANDOFF_MM)
    assert rows[4].Material == "ABSORB" and rows[4].InsideOf == scene.WATER
    assert description["detector"]["z_mm"] == pytest.approx(rows[4].ZPosition)
    # the source is inside the tissue, with its top face at the depth (0.4 mm)
    half_thickness = layout.SOURCE_FULL_WIDTH_MM[2] / 2
    assert rows[5].InsideOf == scene.TISSUE
    assert rows[5].ZPosition + half_thickness == pytest.approx(-0.4)
    assert geometry.faces_called_with == [5]
    assert description["coverslip"]["index_at_system_wavelength"] == 1.52016


def test_build_scene_stops_if_the_coverslip_index_is_not_raycrafters(geometry, monkeypatch):
    monkeypatch.setattr(scene, "read_index", lambda oss, number: 1.5168)  # N-BK7 at 587.6 nm
    with pytest.raises(RuntimeError, match="RayCrafter's is 1.52016"):
        build(geometry)


def test_build_scene_leaves_the_faces_alone_for_an_air_cube(geometry):
    build(geometry, absorb_tissue_faces=False)
    assert geometry.faces_called_with == []
