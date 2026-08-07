"""Widget de grilla: tabla de celdas basada en DataTable de Textual."""

from __future__ import annotations

from rich.text import Text
from textual.coordinate import Coordinate
from textual.message import Message
from textual.widgets import DataTable

from .model.coords import col_to_letters
from .model.workbook import Sheet
from .model.cell import Cell

DEFAULT_ROWS = 200
DEFAULT_COLS = 26


def _cell_render(cell: Cell, selected: bool = False, range_selection_style: str = "") -> str | Text:
    """Texto plano si la celda no tiene color propio ni está seleccionada
    (caso común, barato); si tiene font_color/bg_color o cae dentro de un
    rango seleccionado, un rich.text.Text con ese estilo — DataTable de
    Textual acepta objetos Text como valor de celda y respeta su estilo.
    El resaltado de selección va al final del string de estilo para que
    gane sobre cualquier bg_color propio de la celda (si no, un rango
    seleccionado sería invisible sobre celdas ya coloreadas)."""
    text = cell.display()
    fg = cell.fmt.font_color
    bg = cell.fmt.bg_color
    style_parts = []
    if fg:
        style_parts.append(f"#{fg}")
    if bg:
        style_parts.append(f"on #{bg}")
    if selected and range_selection_style:
        style_parts.append(range_selection_style)
    if not style_parts:
        return text
    return Text(text, style=" ".join(style_parts))


class SheetGrid(DataTable):
    class DragSelect(Message):
        """Gesto de ratón (pulsar/mover/soltar) sobre una celda de datos,
        traducido a coordenadas de hoja 1-indexadas. `phase` distingue el
        inicio del gesto ("start", en mouse-down: quien escuche debe
        REEMPLAZAR cualquier selección anterior por esta celda, no
        extenderla) de los movimientos intermedios ("move") y el final
        ("end", en mouse-up). Clics de la barra de fórmula, cabeceras o
        etiquetas de fila no generan este mensaje (no tienen coordenada de
        celda de datos)."""

        def __init__(self, row: int, col: int, phase: str) -> None:
            self.row = row
            self.col = col
            self.phase = phase
            super().__init__()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cursor_type = "cell"
        self.zebra_stripes = False
        self.show_row_labels = True
        self.n_rows = DEFAULT_ROWS
        self.n_cols = DEFAULT_COLS
        self.range_selection_style: str = ""
        self._dragging = False
        self._last_drag_coord: tuple[int, int] | None = None

    def build(self) -> None:
        self.clear(columns=True)
        for c in range(1, self.n_cols + 1):
            self.add_column(col_to_letters(c), key=f"c{c}", width=10)
        for r in range(1, self.n_rows + 1):
            row_values = ["" for _ in range(self.n_cols)]
            self.add_row(*row_values, key=f"r{r}", label=str(r))

    def refresh_from_sheet(
        self, sheet: Sheet, selection: tuple[int, int, int, int] | None = None
    ) -> None:
        """`selection`, si se da, es (fila1, col1, fila2, col2) 1-indexado y
        ya normalizado (fila1<=fila2, col1<=col2) — las celdas dentro de ese
        rango se pintan con `self.range_selection_style`, tengan o no contenido."""
        sr1 = sc1 = sr2 = sc2 = None
        if selection is not None:
            sr1, sc1, sr2, sc2 = selection

        def in_selection(r: int, c: int) -> bool:
            return selection is not None and sr1 <= r <= sr2 and sc1 <= c <= sc2

        # Clear all data cells first (cheap enough for the default grid size).
        for r in range(1, self.n_rows + 1):
            for c in range(1, self.n_cols + 1):
                if in_selection(r, c) and self.range_selection_style:
                    self.update_cell(f"r{r}", f"c{c}", Text("", style=self.range_selection_style), update_width=False)
                else:
                    self.update_cell(f"r{r}", f"c{c}", "", update_width=False)
        for row, col, cell in sheet.iter_cells():
            if row <= self.n_rows and col <= self.n_cols:
                rendered = _cell_render(cell, in_selection(row, col), self.range_selection_style)
                self.update_cell(f"r{row}", f"c{col}", rendered, update_width=False)

    def selected_coord(self) -> tuple[int, int]:
        coord: Coordinate = self.cursor_coordinate
        return coord.row + 1, coord.column + 1  # both 1-indexed; row labels aren't a real column

    def move_to(self, row: int, col: int) -> None:
        row = max(1, min(row, self.n_rows))
        col = max(1, min(col, self.n_cols))
        self.cursor_coordinate = Coordinate(row - 1, col - 1)

    def focus_on_click(self) -> bool:
        # Durante el "modo apuntar" al escribir una fórmula (clicar celdas
        # para insertar su referencia en vez de escribirla a mano), NO debe
        # robarle el foco al Input de la barra de fórmula — si lo hiciera,
        # on_input_blurred confirmaría la edición a medio escribir en cuanto
        # el usuario clicase la primera celda.
        app = self.app
        if getattr(app, "editing", False):
            try:
                bar_value = app.query_one("#formula_bar").value
            except Exception:
                bar_value = ""
            if bar_value.startswith("="):
                return False
        return True

    def _coord_from_meta(self, event) -> tuple[int, int] | None:
        meta = event.style.meta
        if "row" not in meta or "column" not in meta:
            return None
        row_index, col_index = meta["row"], meta["column"]
        if row_index < 0 or col_index < 0:  # cabecera o etiqueta de fila
            return None
        row = min(max(row_index + 1, 1), self.n_rows)
        col = min(max(col_index + 1, 1), self.n_cols)
        return row, col

    async def _on_mouse_down(self, event) -> None:
        await super()._on_mouse_down(event)
        coord = self._coord_from_meta(event)
        if coord is not None:
            self._dragging = True
            self._last_drag_coord = coord
            self.post_message(self.DragSelect(*coord, phase="start"))

    async def _on_mouse_move(self, event) -> None:
        # DataTable._on_mouse_move es síncrono (no async), a diferencia de
        # _on_mouse_down/_on_mouse_up de Widget — no lleva await.
        super()._on_mouse_move(event)
        if self._dragging:
            coord = self._coord_from_meta(event)
            # Solo cuenta como "move" si de verdad cambia de celda — un
            # clic simple (sin arrastre real) puede llegar acompañado de un
            # MouseMove a la MISMA celda (según cómo el terminal/Pilot
            # reporte el gesto), y no debe tratarse como el inicio de un
            # arrastre.
            if coord is not None and coord != self._last_drag_coord:
                self._last_drag_coord = coord
                self.post_message(self.DragSelect(*coord, phase="move"))

    async def _on_mouse_up(self, event) -> None:
        was_dragging = self._dragging
        self._dragging = False
        if was_dragging:
            coord = self._coord_from_meta(event)
            if coord is not None:
                self.post_message(self.DragSelect(*coord, phase="end"))
        await super()._on_mouse_up(event)
