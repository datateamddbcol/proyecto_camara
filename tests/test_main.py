from proyectocam.main import saludar


def test_saludar_por_defecto() -> None:
    assert saludar() == "Hola, mundo!"


def test_saludar_con_nombre() -> None:
    assert saludar("Python") == "Hola, Python!"
