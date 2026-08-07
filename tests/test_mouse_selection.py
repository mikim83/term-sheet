"""Tests de QA end-to-end de interacción con el ratón: clic simple vs doble
clic para editar, arrastrar para seleccionar un rango, y el "modo apuntar"
al escribir una fórmula (clicar/arrastrar celdas para insertar su
referencia). Incluye la regresión original que motivó todo esto: editar una
celda y hacer clic en otra sin pulsar Enter dejaba `editing` pegado en True
para siempre, y el doble clic dejaba de funcionar en cualquier celda.

Usan el modo headless de Textual (`run_test()` + `Pilot`). Dos técnicas de
ratón distintas, a propósito:
- `pilot.click()` / `pilot.double_click()` sintetizan un evento `Click` real
  (con el número de clics encadenados correcto) — es la única forma fiel de
  probar el propio "doble clic entra en edición" de TermSheet, que en
  realidad es "clicar dos veces la celda ya seleccionada" (ver DataTable
  `_on_click`: solo dispara `CellSelected` si la celda pulsada coincide con
  el cursor actual).
- `pilot.mouse_down()` + `pilot.mouse_up()` en offsets distintos simulan un
  arrastre real (célula de bajada != célula de subida), algo que
  `pilot.click()` no puede expresar (siempre clica en un único punto).
  OJO: estas dos llamadas NO sintetizan un evento `Click` (bypassean esa
  lógica de `App.on_event`), así que no sirven para probar el doble clic.
"""

import asyncio

from termsheet.app import TermSheetApp
from textual.widgets import Input


def run(coro):
    return asyncio.run(coro)


def _offset_for(grid, row1: int, col1: int) -> tuple[int, int]:
    """Offset en pantalla (relativo a SheetGrid) de la celda 1-indexada
    (row1, col1), calculado a partir de la geometría real de la tabla."""
    fixed = grid._get_fixed_offset()
    col_w = grid.ordered_columns[0].get_render_width(grid)
    row_h = grid.ordered_rows[0].height
    x = fixed.left + (col1 - 1) * col_w + col_w // 2
    y = fixed.top + (row1 - 1) * row_h
    return x, y


# -- clic simple vs doble clic ------------------------------------------------


def test_single_click_selects_without_editing():
    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            await pilot.click("SheetGrid", offset=_offset_for(grid, 5, 5))
            await pilot.pause()
            return grid.selected_coord(), app.editing

    coord, editing = run(scenario())
    assert coord == (5, 5)
    assert editing is False


def test_second_click_on_same_cell_enters_edit_mode():
    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            offset = _offset_for(grid, 5, 5)
            await pilot.click("SheetGrid", offset=offset)
            await pilot.pause()
            await pilot.click("SheetGrid", offset=offset)
            await pilot.pause()
            return app.editing, app._editing_coord

    editing, coord = run(scenario())
    assert editing is True
    assert coord == (5, 5)


def test_double_click_helper_enters_edit_mode():
    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            await pilot.double_click("SheetGrid", offset=_offset_for(grid, 3, 2))
            await pilot.pause()
            return app.editing, app._editing_coord

    editing, coord = run(scenario())
    assert editing is True
    assert coord == (3, 2)


# -- regresión: editar y clicar fuera sin pulsar Enter -----------------------


def test_clicking_away_while_editing_commits_to_the_original_cell():
    """Bug original: doble clic en (1,1), escribir "hola", clicar (2,2) sin
    pulsar Enter. Antes del fix, `editing` se quedaba pegado en True para
    siempre y el texto no se guardaba en la celda correcta."""

    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            grid.move_to(1, 1)
            app.action_edit_cell()
            await pilot.pause()
            for ch in "hola":
                await pilot.press(ch)
            await pilot.click("SheetGrid", offset=_offset_for(grid, 2, 2))
            await pilot.pause()
            sheet = app.workbook.active_sheet
            return app.editing, sheet.get_raw(1, 1), sheet.get_raw(2, 2)

    editing, cell_1_1, cell_2_2 = run(scenario())
    assert editing is False
    assert cell_1_1 == "hola"
    assert cell_2_2 == ""


def test_double_click_still_works_on_any_cell_after_clicking_away():
    """La consecuencia visible del bug: tras el escenario anterior, el
    doble clic dejaba de reaccionar en CUALQUIER celda."""

    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            grid.move_to(1, 1)
            app.action_edit_cell()
            await pilot.pause()
            for ch in "hola":
                await pilot.press(ch)
            await pilot.click("SheetGrid", offset=_offset_for(grid, 2, 2))
            await pilot.pause()

            offset = _offset_for(grid, 7, 7)
            await pilot.click("SheetGrid", offset=offset)
            await pilot.pause()
            await pilot.click("SheetGrid", offset=offset)
            await pilot.pause()
            return app.editing, app._editing_coord

    editing, coord = run(scenario())
    assert editing is True
    assert coord == (7, 7)


def test_escape_while_editing_does_not_commit():
    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            grid.move_to(1, 1)
            app.action_edit_cell()
            await pilot.pause()
            for ch in "borrame":
                await pilot.press(ch)
            await pilot.press("escape")
            await pilot.pause()
            return app.editing, app.workbook.active_sheet.get_raw(1, 1)

    editing, value = run(scenario())
    assert editing is False
    assert value == ""


# -- arrastrar para seleccionar un rango -------------------------------------


def test_dragging_selects_a_range():
    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            await pilot.mouse_down("SheetGrid", offset=_offset_for(grid, 3, 3))
            await pilot.mouse_up("SheetGrid", offset=_offset_for(grid, 5, 6))
            await pilot.pause()
            return app._selection_bounds(), grid.selected_coord(), app.editing

    bounds, coord, editing = run(scenario())
    assert bounds == (3, 3, 5, 6)
    assert coord == (5, 6)
    assert editing is False


def test_click_after_drag_selection_replaces_it():
    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            await pilot.mouse_down("SheetGrid", offset=_offset_for(grid, 3, 3))
            await pilot.mouse_up("SheetGrid", offset=_offset_for(grid, 5, 5))
            await pilot.pause()
            await pilot.click("SheetGrid", offset=_offset_for(grid, 1, 1))
            await pilot.pause()
            return app._selection_bounds(), app.anchor

    bounds, anchor = run(scenario())
    assert bounds == (1, 1, 1, 1)
    assert anchor is None


def test_plain_arrow_after_mouse_drag_collapses_selection():
    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            await pilot.mouse_down("SheetGrid", offset=_offset_for(grid, 3, 3))
            await pilot.mouse_up("SheetGrid", offset=_offset_for(grid, 5, 5))
            await pilot.pause()
            await pilot.press("right")
            await pilot.pause()
            return app.anchor

    assert run(scenario()) is None


# -- "modo apuntar" al escribir una fórmula ----------------------------------


def test_clicking_a_cell_while_typing_a_formula_inserts_its_reference():
    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            bar = app.query_one("#formula_bar", Input)
            grid.move_to(1, 1)
            app.action_edit_cell()
            await pilot.pause()
            for ch in "=SUMA(":
                await pilot.press(ch)
            await pilot.click("SheetGrid", offset=_offset_for(grid, 6, 6))
            await pilot.pause()
            for ch in ")":
                await pilot.press(ch)
            await pilot.press("enter")
            await pilot.pause()
            return bar.value, app.workbook.active_sheet.get_raw(1, 1), app.editing

    value_during, saved, editing = run(scenario())
    assert saved == "=SUMA(F6)"
    assert editing is False


def test_dragging_while_typing_a_formula_inserts_a_range_reference():
    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            bar = app.query_one("#formula_bar", Input)
            grid.move_to(1, 1)
            app.action_edit_cell()
            await pilot.pause()
            for ch in "=SUMA(":
                await pilot.press(ch)
            await pilot.mouse_down("SheetGrid", offset=_offset_for(grid, 3, 3))
            await pilot.mouse_up("SheetGrid", offset=_offset_for(grid, 4, 4))
            await pilot.pause()
            return bar.value, app.editing

    value, editing = run(scenario())
    assert value == "=SUMA(C3:D4"
    assert editing is True  # sigue editando: aún falta cerrar el paréntesis


def test_clicking_a_cell_while_typing_does_not_steal_focus_from_input():
    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            bar = app.query_one("#formula_bar", Input)
            grid.move_to(1, 1)
            app.action_edit_cell()
            await pilot.pause()
            for ch in "=SUMA(":
                await pilot.press(ch)
            await pilot.click("SheetGrid", offset=_offset_for(grid, 6, 6))
            await pilot.pause()
            return bar.has_focus

    assert run(scenario()) is True


def test_point_mode_only_applies_to_formulas_not_plain_text():
    """Si el texto que se está editando NO empieza por "=", clicar otra
    celda debe comportarse como antes (confirmar la edición), no insertar
    la referencia como texto."""

    async def scenario():
        app = TermSheetApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            grid = app.query_one("SheetGrid")
            bar = app.query_one("#formula_bar", Input)
            grid.move_to(1, 1)
            app.action_edit_cell()
            await pilot.pause()
            for ch in "F6":  # texto suelto, no fórmula
                await pilot.press(ch)
            await pilot.click("SheetGrid", offset=_offset_for(grid, 6, 6))
            await pilot.pause()
            return app.workbook.active_sheet.get_raw(1, 1), app.editing

    value, editing = run(scenario())
    assert value == "F6"
    assert editing is False
