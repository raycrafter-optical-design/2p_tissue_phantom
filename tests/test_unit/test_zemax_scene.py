"""The scene builder's logic (parameters by header, model glass, HG scatter) on fake OpticStudio objects."""

from types import SimpleNamespace

import pytest

from phantom_tools.zemax import scatter_scene as scene
from phantom_tools.zemax.zemax_session import Run, anonymise_path, enum_member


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


def test_a_missing_header_falls_back_to_the_par_number_with_a_warning():
    run = make_run()
    row = Row(["Something", "Else"])
    scene.set_parameters(ZOS, run, row, [(("x1halfwidth",), 5.0, 2, "double")])
    assert row.cells["Par2"].DoubleValue == 5.0
    assert run.warnings and "assumed Par2" in run.warnings[0]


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


def test_model_glass_warns_when_the_index_cannot_be_read():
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
    found = scene.set_model_glass(
        zos, run, SimpleNamespace(ObjectNumber=1, MaterialCell=Cell()), 1.335
    )
    assert found["index_at_system_wavelength"] is None
    assert "NOT verified" in run.warnings[0]


def test_session_helpers():
    assert anonymise_path("C:\\Users\\rob\\Documents\\Zemax") == "C:/Users/~/Documents/Zemax"
    assert enum_member(SimpleNamespace(None_=7), "None", "None_") == 7
    with pytest.raises(AttributeError):
        enum_member(SimpleNamespace(), "None")
