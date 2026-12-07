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
    """A volume's coat/scatter data with three faces numbered from 0 (as Z0 found for a Rectangular Volume).

    ``GetFaceData`` returns a fresh object each time. Its ``FaceIs`` is committed to the store only
    if the face is custom (``UseCustomSettings`` first), as the first Z0 run suggested: a setting
    on a non-custom face reads back from the same object but not from a fresh one.
    """

    def __init__(self, commits_without_custom=False, never_commits=False):
        self.NumberOfFaces = 3
        self.store = {i: {"FaceIs": "ObjectDefault", "IsCustom": False} for i in range(3)}
        self.commits_without_custom = commits_without_custom
        self.never_commits = never_commits

    def GetFaceData(self, i):
        if i not in self.store:
            raise IndexError(i)
        return FakeFace(self, i)


class FakeFace:
    def __init__(self, owner, number):
        object.__setattr__(self, "owner", owner)
        object.__setattr__(self, "FaceNumber", number)
        object.__setattr__(self, "FaceName", f"Face {number}")
        object.__setattr__(self, "IsProfile", False)
        object.__setattr__(self, "IsReadOnly", False)
        object.__setattr__(self, "IsValid", True)
        object.__setattr__(self, "local", owner.store[number]["FaceIs"])

    IsCustom = property(lambda self: self.owner.store[self.FaceNumber]["IsCustom"])
    FaceIs = property(lambda self: self.local)

    @FaceIs.setter
    def FaceIs(self, value):
        object.__setattr__(self, "local", str(value))
        store = self.owner.store[self.FaceNumber]
        if not self.owner.never_commits and (
            store["IsCustom"] or self.owner.commits_without_custom
        ):
            store["FaceIs"] = str(value)

    def UseCustomSettings(self):
        self.owner.store[self.FaceNumber]["IsCustom"] = True
        return True


class Absorbing:
    def __str__(self):
        return "Absorbing"


FACE_ZOS = SimpleNamespace(
    ZOSAPI=SimpleNamespace(
        Editors=SimpleNamespace(
            NCE=SimpleNamespace(FaceIsType=SimpleNamespace(Absorbing=Absorbing()))
        )
    )
)


def tissue_row(coat):
    return SimpleNamespace(ObjectNumber=1, CoatScatterData=coat)


def test_every_tissue_face_but_the_top_is_made_absorbing():
    coat = FakeFaces()
    report = scene.set_tissue_faces(FACE_ZOS, tissue_row(coat), open_face=2)
    assert [r["face"] for r in report] == [0, 1, 2]
    assert [coat.store[i]["FaceIs"] for i in range(3)] == [
        "Absorbing",
        "Absorbing",
        "ObjectDefault",
    ]
    assert report[0]["before"]["IsCustom"] is False and report[0]["after"]["FaceIs"] == "Absorbing"


def test_a_setting_that_reads_back_from_the_same_object_but_is_not_kept_is_caught():
    # the first Z0 run: the face read back Absorbing from the object it was set on, and the trace
    # ignored it, so every face looked the same
    coat = FakeFaces(never_commits=True)
    with pytest.raises(RuntimeError, match="asked Absorbing, read back"):
        scene.set_tissue_faces(FACE_ZOS, tissue_row(coat), open_face=2)


def test_only_one_face_can_be_made_absorbing_to_find_the_top():
    coat = FakeFaces()
    scene.set_tissue_faces(FACE_ZOS, tissue_row(coat), open_face=None, only_face=1)
    assert [coat.store[i]["FaceIs"] for i in range(3)] == [
        "ObjectDefault",
        "Absorbing",
        "ObjectDefault",
    ]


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

    def faces(zos, row, open_face, oss=None, only_face=None):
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


class Wavelengths:
    def __init__(self, count):
        self.count, self.removed = count, 0
        self.first = SimpleNamespace(Wavelength=0.55)

    NumberOfWavelengths = property(lambda self: self.count)

    def RemoveWavelength(self, position):
        self.count -= 1
        return True

    def GetWavelength(self, position):
        return self.first


class NonSeq:
    """OpticStudio's limits: the intersections cap at 4000 (as Z0 found), the rest take their value."""

    def __init__(self):
        self.values = dict(
            MaximumIntersectionsPerRay=100,
            MaximumSegmentsPerRay=500,
            MinimumRelativeRayIntensity=1e-3,
            MinimumAbsoluteRayIntensity=0.0,
            SimpleRaySplitting=False,
        )
        self.reject = None

    def __getattr__(self, name):
        if name in ("values", "reject"):
            raise AttributeError(name)
        return self.values[name]

    def __setattr__(self, name, value):
        if name in ("values", "reject"):
            object.__setattr__(self, name, value)
        elif name == self.reject:
            pass
        elif name == "MaximumIntersectionsPerRay":
            self.values[name] = min(value, 4000)
        else:
            self.values[name] = value


def fake_system(wavelengths=3):
    data = NonSeq()
    oss = SimpleNamespace(
        SystemData=SimpleNamespace(
            Wavelengths=Wavelengths(wavelengths),
            NonSequentialData=data,
            Units=SimpleNamespace(LensUnits="Millimeters"),
        )
    )
    return oss, data


def test_the_intersection_cap_is_accepted_and_recorded_and_one_wavelength_is_left():
    oss, _ = fake_system()
    run = Run(None, oss, None, {})
    found = scene.set_system(None, run, 100_000, 0.52)
    assert found["MaximumIntersectionsPerRay"]["now"] == 4000
    assert found["MaximumIntersectionsPerRay"]["capped_by_opticstudio"]
    assert found["MaximumSegmentsPerRay"]["now"] == 100_000
    assert found["trace_cap"] == 4000
    assert found["wavelengths_before"] == 3 and oss.SystemData.Wavelengths.count == 1
    assert found["MinimumRelativeRayIntensity"]["now"] == scene.MINIMUM_RELATIVE_INTENSITY


def test_another_limit_that_does_not_take_still_stops_the_scene():
    oss, data = fake_system()
    data.reject = "MinimumRelativeRayIntensity"
    with pytest.raises(RuntimeError, match="MinimumRelativeRayIntensity"):
        scene.set_system(None, Run(None, oss, None, {}), 100_000, 0.52)


def test_get_index_is_called_with_the_systems_wavelength_count():
    calls = []

    def get_index(number, count, *array):
        calls.append((number, count, len(array)))
        if count != 3:  # OpticStudio: "numberOfWavelengths does not match indexAtWavelength"
            raise ValueError("numberOfWavelengths does not match indexAtWavelength")
        return (count, [1.52016, 1.5, 1.5])

    oss = SimpleNamespace(
        SystemData=SimpleNamespace(Wavelengths=SimpleNamespace(NumberOfWavelengths=3)),
        NCE=SimpleNamespace(GetIndex=get_index),
    )
    errors = []
    assert scene.read_index(oss, 1, errors) == 1.52016
    assert calls[0][:2] == (1, 3)
    # a failure is reported, not hidden
    broken = SimpleNamespace(
        NCE=SimpleNamespace(GetIndex=lambda *a: (_ for _ in ()).throw(ValueError("x")))
    )
    errors = []
    assert scene.read_index(broken, 1, errors) is None and errors


def test_an_index_measured_by_snells_law_stands_in_when_get_index_fails():
    run = Run(None, SimpleNamespace(), None, {"index_overrides": {"coverslip": {"index": 1.52016}}})
    scene.check_index(run, "coverslip", None, 1.52016, 1e-4)  # no error, no warning
    assert not run.warnings
    with pytest.raises(RuntimeError, match="Snell"):
        scene.check_index(
            Run(
                None, SimpleNamespace(), None, {"index_overrides": {"coverslip": {"index": 1.5168}}}
            ),
            "coverslip",
            None,
            1.52016,
            1e-4,
        )


def test_a_cap_below_the_minimum_stops_z1_but_not_z0():
    oss, data = fake_system()
    data.values["MaximumIntersectionsPerRay"] = 100
    data.reject = "MaximumIntersectionsPerRay"  # the setting does not take: reads back the default
    with pytest.raises(RuntimeError, match="below 1000"):
        scene.set_system(None, Run(None, oss, None, {}), 100_000, 0.52)
    z0 = Run(None, oss, None, {"min_trace_cap": 0})
    assert scene.set_system(None, z0, 100_000, 0.52)["trace_cap"] == 100


def test_the_coverslip_index_source_is_not_called_snell_unless_it_was_measured():
    bare = Run(None, SimpleNamespace(), None, {})
    assert scene._index_source(bare, 1.52) == "GetIndex"
    assert scene._index_source(bare, None) == "unverified"
    measured = Run(
        None, SimpleNamespace(), None, {"index_overrides": {"coverslip": {"index": 1.52}}}
    )
    assert scene._index_source(measured, None) == "snell"


class PlacedRow:
    """A row that stores positions as OpticStudio does (to 12 digits) and keeps InsideOf in a cell."""

    ObjectNumber = 4

    def __init__(self, inside_of_property_works=True):
        self._inside = 0
        self.works = inside_of_property_works
        self.XPosition = self.YPosition = self.ZPosition = 0.0
        self.InsideOfCell = SimpleNamespace(IntegerValue=0)

    @property
    def InsideOf(self):
        return self._inside if self.works else self.InsideOfCell.IntegerValue

    @InsideOf.setter
    def InsideOf(self, value):
        if self.works:
            self._inside = value
        else:
            raise ValueError("read only")

    def __setattr__(self, name, value):
        if name in ("XPosition", "YPosition", "ZPosition"):
            value = float(f"{value:.12g}")
        object.__setattr__(self, name, value)


def test_place_accepts_a_float_that_opticstudio_stores_rounded():
    row = PlacedRow()
    got = scene.place(row, 0.0, 0.0, 0.1 + 0.02, 3, "detector")  # 0.12000000000000001 in Python
    assert row.ZPosition == 0.12 and row.InsideOf == 3
    assert got["asked"]["z"] == 0.1 + 0.02 and got["read"]["z"] == 0.12


def test_place_falls_back_to_the_inside_of_cell():
    row = PlacedRow(inside_of_property_works=False)
    assert scene.place(row, 0.0, 0.0, 0.0, 3)["read"]["inside_of"] == 3


def test_place_says_exactly_what_was_asked_and_what_was_read():
    row = PlacedRow()
    row.__class__ = type(
        "Stuck", (PlacedRow,), {"InsideOf": property(lambda self: 0, lambda s, v: None)}
    )
    with pytest.raises(RuntimeError) as error:
        scene.place(row, 0.0, 0.0, 0.12, 3)
    message = str(error.value)
    assert "object 4 did not take ['inside_of']" in message
    assert "'inside_of': 3" in message and "read back" in message and "'inside_of': 0" in message


def test_model_glass_starts_from_the_snell_nd_and_the_get_index_read_back_decides():
    state = {"nd": None, "starts": []}

    class Model:
        def __setattr__(self, name, value):
            if name == "IndexNd":
                state["nd"] = value
                state["starts"].append(value)

    class Cell:
        def CreateSolveType(self, kind):
            return SimpleNamespace(_S_MaterialModel=Model())

        def SetSolveData(self, solve):
            pass

    oss = SimpleNamespace(
        update_status=lambda: None,
        NCE=SimpleNamespace(GetIndex=lambda number, count: (count, [state["nd"] + 0.0022])),
    )
    run = Run(None, oss, None, {"index_overrides": {"model:1.335": {"nd": 1.3328, "index": 1.335}}})
    zos = SimpleNamespace(
        ZOSAPI=SimpleNamespace(
            Editors=SimpleNamespace(SolveType=SimpleNamespace(MaterialModel="MaterialModel"))
        )
    )
    row = SimpleNamespace(ObjectNumber=1, MaterialCell=Cell())
    found = scene.set_model_glass(zos, run, row, 1.335)
    assert state["starts"][0] == 1.3328  # not 1.335
    assert found["nd"] == pytest.approx(1.3328, abs=1e-5) and found["index_from"] == "GetIndex"
