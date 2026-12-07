"""Smoke test: the package imports."""


def test_package_imports():
    """The package can be imported."""
    import phantom_tools

    assert phantom_tools.__doc__
