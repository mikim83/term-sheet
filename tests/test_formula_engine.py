from termsheet.model.formula_engine import Engine
from termsheet.model.workbook import Workbook


def make_engine():
    wb = Workbook()
    return wb, wb.active_sheet, Engine(wb)


def test_basic_arithmetic():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "10")
    sheet.set_raw(1, 2, "20")
    sheet.set_raw(1, 3, "=A1+B1*2")
    eng.recalculate()
    assert sheet.get_cell(1, 3).value == 50


def test_sum_range():
    wb, sheet, eng = make_engine()
    for c in range(1, 4):
        sheet.set_raw(1, c, str(c * 10))
    sheet.set_raw(2, 1, "=SUMA(A1:C1)")
    eng.recalculate()
    assert sheet.get_cell(2, 1).value == 60


def test_if_function():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "10")
    sheet.set_raw(1, 2, '=SI(A1>5,"grande","pequeno")')
    eng.recalculate()
    assert sheet.get_cell(1, 2).value == "grande"


def test_div_zero_error():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "=1/0")
    eng.recalculate()
    assert sheet.get_cell(1, 1).error == "#DIV/0!"


def test_circular_reference():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "=B1")
    sheet.set_raw(1, 2, "=A1")
    eng.recalculate()
    assert sheet.get_cell(1, 1).error == "#CIRC!"
    assert sheet.get_cell(1, 2).error == "#CIRC!"


def test_vlookup():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "1")
    sheet.set_raw(1, 2, "uno")
    sheet.set_raw(2, 1, "2")
    sheet.set_raw(2, 2, "dos")
    sheet.set_raw(3, 1, "=BUSCARV(2,A1:B2,2)")
    eng.recalculate()
    assert sheet.get_cell(3, 1).value == "dos"


def test_cross_sheet_cell_reference():
    wb = Workbook(sheets=[])
    s1 = wb.add_sheet("Hoja1")
    s2 = wb.add_sheet("Hoja2")
    s1.set_raw(1, 1, "10")
    s2.set_raw(1, 1, "=Hoja1!A1+5")
    eng = Engine(wb)
    eng.recalculate()
    assert s2.get_cell(1, 1).value == 15
    assert s2.get_cell(1, 1).error is None


def test_cross_sheet_range_in_function():
    wb = Workbook(sheets=[])
    s1 = wb.add_sheet("Datos")
    s2 = wb.add_sheet("Resumen")
    s1.set_raw(1, 1, "10")
    s1.set_raw(1, 2, "20")
    s2.set_raw(1, 1, "=SUMA(Datos!A1:B1)")
    eng = Engine(wb)
    eng.recalculate()
    assert s2.get_cell(1, 1).value == 30


def test_cross_sheet_reference_with_quoted_name_with_spaces():
    wb = Workbook(sheets=[])
    s1 = wb.add_sheet("Mi Hoja Con Espacios")
    s2 = wb.add_sheet("Otra")
    s1.set_raw(1, 1, "7")
    s2.set_raw(1, 1, "='Mi Hoja Con Espacios'!A1*2")
    eng = Engine(wb)
    eng.recalculate()
    assert s2.get_cell(1, 1).value == 14


def test_cross_sheet_reference_chained_through_three_sheets():
    wb = Workbook(sheets=[])
    s1 = wb.add_sheet("A")
    s2 = wb.add_sheet("B")
    s3 = wb.add_sheet("C")
    s1.set_raw(1, 1, "1")
    s2.set_raw(1, 1, "=A!A1+1")
    s3.set_raw(1, 1, "=B!A1+1")
    eng = Engine(wb)
    eng.recalculate()
    assert s3.get_cell(1, 1).value == 3


def test_cross_sheet_reference_to_missing_sheet_gives_ref_error():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "=NoExiste!A1")
    eng.recalculate()
    assert sheet.get_cell(1, 1).error == "#REF!"


# -- funciones estadísticas/agregado -----------------------------------------


def test_average_and_promedio():
    wb, sheet, eng = make_engine()
    for c, n in enumerate([10, 20, 30], start=1):
        sheet.set_raw(1, c, str(n))
    sheet.set_raw(2, 1, "=PROMEDIO(A1:C1)")
    sheet.set_raw(2, 2, "=AVERAGE(A1:C1)")
    eng.recalculate()
    assert sheet.get_cell(2, 1).value == 20
    assert sheet.get_cell(2, 2).value == 20


def test_average_of_empty_range_is_div_zero_error():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "=PROMEDIO(A5:A9)")
    eng.recalculate()
    assert sheet.get_cell(1, 1).error == "#DIV/0!"


def test_count_only_counts_numbers_not_text():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "10")
    sheet.set_raw(1, 2, "hola")
    sheet.set_raw(1, 3, "20")
    sheet.set_raw(2, 1, "=CONTAR(A1:C1)")
    eng.recalculate()
    assert sheet.get_cell(2, 1).value == 2


def test_counta_counts_any_non_empty_cell():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "10")
    sheet.set_raw(1, 2, "hola")
    sheet.set_raw(2, 1, "=CONTARA(A1:C1)")
    eng.recalculate()
    assert sheet.get_cell(2, 1).value == 2


def test_max_and_min():
    wb, sheet, eng = make_engine()
    for c, n in enumerate([3, 9, -2, 7], start=1):
        sheet.set_raw(1, c, str(n))
    sheet.set_raw(2, 1, "=MAX(A1:D1)")
    sheet.set_raw(2, 2, "=MIN(A1:D1)")
    eng.recalculate()
    assert sheet.get_cell(2, 1).value == 9
    assert sheet.get_cell(2, 2).value == -2


# -- lógicas ------------------------------------------------------------------


def test_and_or_y_o():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "=Y(1>0,2>1)")
    sheet.set_raw(1, 2, "=Y(1>0,2<1)")
    sheet.set_raw(1, 3, "=O(1<0,2>1)")
    sheet.set_raw(1, 4, "=O(1<0,2<1)")
    eng.recalculate()
    assert sheet.get_cell(1, 1).value is True
    assert sheet.get_cell(1, 2).value is False
    assert sheet.get_cell(1, 3).value is True
    assert sheet.get_cell(1, 4).value is False


# -- texto --------------------------------------------------------------------


def test_concat_concatenar():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "Hola")
    sheet.set_raw(1, 2, " mundo")
    sheet.set_raw(2, 1, "=CONCATENAR(A1,B1)")
    sheet.set_raw(2, 2, "=CONCAT(A1,B1)")
    eng.recalculate()
    assert sheet.get_cell(2, 1).value == "Hola mundo"
    assert sheet.get_cell(2, 2).value == "Hola mundo"


def test_ampersand_operator_concatenates_like_concat():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "Hola")
    sheet.set_raw(1, 2, "=A1&\" mundo\"")
    eng.recalculate()
    assert sheet.get_cell(1, 2).value == "Hola mundo"


# -- matemáticas ---------------------------------------------------------------


def test_abs():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "=ABS(-7)")
    sheet.set_raw(1, 2, "=ABS(7)")
    eng.recalculate()
    assert sheet.get_cell(1, 1).value == 7
    assert sheet.get_cell(1, 2).value == 7


def test_round_redondear_default_and_explicit_digits():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "=REDONDEAR(3.14159)")
    sheet.set_raw(1, 2, "=REDONDEAR(3.14159,2)")
    sheet.set_raw(1, 3, "=ROUND(3.14159,2)")
    eng.recalculate()
    assert sheet.get_cell(1, 1).value == 3
    assert sheet.get_cell(1, 2).value == 3.14
    assert sheet.get_cell(1, 3).value == 3.14


# -- IFERROR --------------------------------------------------------------------


def test_iferror_catches_error_in_first_argument():
    """Regresión: la evaluación de argumentos es "eager" en el motor, así
    que un error en el primer argumento de IFERROR lanzaba la excepción
    antes de que la propia función IFERROR tuviera ocasión de capturarlo
    — devolvía el error original en vez del valor de repuesto."""
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, '=IFERROR(1/0,"repuesto")')
    eng.recalculate()
    cell = sheet.get_cell(1, 1)
    assert cell.value == "repuesto"
    assert cell.error is None


def test_iferror_returns_original_value_when_no_error():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, '=IFERROR(5+5,"repuesto")')
    eng.recalculate()
    assert sheet.get_cell(1, 1).value == 10


def test_iferror_catches_error_from_referenced_cell_that_already_errored():
    wb, sheet, eng = make_engine()
    sheet.set_raw(1, 1, "=1/0")
    sheet.set_raw(1, 2, '=IFERROR(A1,"repuesto")')
    eng.recalculate()
    assert sheet.get_cell(1, 1).error == "#DIV/0!"
    assert sheet.get_cell(1, 2).value == "repuesto"
