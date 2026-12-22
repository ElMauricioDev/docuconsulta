import pytest

_MEDICIONES = pytest.StashKey[list]()


@pytest.fixture
def medicion(request):
    """Registra un valor para el resumen final y comprueba su límite."""

    def registrar(nombre, valor, unidad, *, minimo=None, maximo=None):
        limite = f"≥ {minimo}" if minimo is not None else f"≤ {maximo}"
        request.config.stash.setdefault(_MEDICIONES, []).append((nombre, valor, unidad, limite))
        assert minimo is None or valor >= minimo, f"{nombre}: {valor:.1f} {unidad}"
        assert maximo is None or valor <= maximo, f"{nombre}: {valor:.1f} {unidad}"

    return registrar


def pytest_terminal_summary(terminalreporter, config):
    mediciones = config.stash.get(_MEDICIONES, [])
    if mediciones:
        terminalreporter.section("rendimiento")
        for nombre, valor, unidad, limite in mediciones:
            terminalreporter.write_line(f"{nombre:<48}{valor:>10.1f} {unidad:<12} límite {limite}")
