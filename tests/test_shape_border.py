"""Rectangles and ellipses without their border: only the fill is drawn."""
import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from snipforge.editor import saved_styles
from snipforge.editor.canvas import document_version
from snipforge.editor.panel import PropertiesPanel
from snipforge.editor.quick_styles import QUICK_STYLES, changes_for
from snipforge.editor.quick_tiles import describe
from snipforge.editor.style import STYLE_FIELDS, Style, has_border
from snipforge.editor.style_sample import paint_sample
from tests.test_editor import drag, make_canvas
from tests.test_fill_and_lines import BLUE, RED, close, over_white, pixel, visible
from tests.test_panel import click


@pytest.fixture
def wired(qapp, white_image):
    """A canvas with a selected shape, and the panel showing it, joined up as in the editor window."""
    def make(kind="rect"):
        canvas, panel = make_canvas(white_image), PropertiesPanel()
        panel.changed.connect(lambda changes: canvas.apply_style(**changes))
        canvas.selection_changed.connect(lambda: panel.load(*canvas.style_target(), has_selection=True))
        item = drag(canvas, kind, (20, 20), (100, 80))
        canvas._select([item])
        canvas.apply_style(shadow=False, width=6.0)
        return canvas, panel, item
    return make


def row_shown(panel, key) -> bool:
    return not panel.switch(key).parentWidget().isHidden()


# --- the style ------------------------------------------------------------------------------
def test_shapes_have_a_border_unless_told_otherwise():
    assert Style().border and Style.from_dict({}).border and Style.from_dict({"border": "no"}).border
    bare = Style(fill=True, border=False)
    assert Style.from_dict(bare.to_dict()) == bare and not has_border(bare)
    assert has_border(Style(fill=False, border=False))  # a hollow shape with no border would be invisible
    assert {kind for kind, fields in STYLE_FIELDS.items() if "border" in fields} == {"rect", "ellipse"}


def test_only_a_snip_that_uses_it_needs_the_newer_document():
    state = {"kind": "rect", "pos": [0, 0], "z": 0, "size": [9, 9], "style": Style(fill=True).to_dict()}
    assert document_version([state]) == 1
    assert document_version([{**state, "style": Style(fill=True, border=False).to_dict()}]) == 3


# --- on the snip ----------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["rect", "ellipse"])
def test_the_border_goes_and_the_fill_stays(wired, kind):
    canvas, _panel, item = wired(kind)
    canvas.apply_style(fill=True, color=RED, fill_color=BLUE, fill_opacity=50)
    assert close(pixel(canvas, 20, 50), QColor(RED), tolerance=40)
    canvas.apply_style(border=False)
    assert close(pixel(canvas, 18, 50), QColor("white"))  # where the border's outer half was
    assert close(pixel(canvas, 22, 50), over_white(BLUE, 0.5))  # and its inner half
    assert close(pixel(canvas, 60, 50), over_white(BLUE, 0.5))
    assert item.shape().contains(item.mapFromScene(60, 50))  # still picked up by its inside


def test_taking_the_border_off_a_hollow_shape_fills_it(wired):
    canvas, _panel, item = wired()
    assert not item.style.fill
    canvas.apply_style(border=False)
    assert item.style.fill and not item.style.border
    canvas.undo_stack.undo()
    assert item.style.border and not item.style.fill  # both in one step


def test_emptying_a_shape_with_no_border_brings_its_border_back(wired):
    canvas, _panel, item = wired()
    canvas.apply_style(border=False)
    canvas.apply_style(fill=False)
    assert item.style.border and not item.style.fill


def test_other_markup_in_the_selection_is_left_alone(wired):
    canvas, _panel, rect = wired()
    arrow = drag(canvas, "arrow", (120, 20), (180, 80))
    before = arrow.style
    canvas._select([rect, arrow])
    canvas.apply_style(border=False)
    assert not rect.style.border and arrow.style == before


def test_the_next_shape_you_draw_has_no_border_either(wired):
    canvas, _panel, _item = wired()
    canvas.apply_style(border=False)
    assert not has_border(drag(canvas, "rect", (120, 20), (180, 80)).style)


# --- the panel ------------------------------------------------------------------------------
def test_the_border_switch_works_on_a_shape_already_drawn(wired):
    canvas, panel, item = wired()
    assert row_shown(panel, "border") and panel.switch("border").isChecked()
    assert visible(panel, "size") and not panel._line_row.isHidden()
    click(panel.switch("border"))
    assert not has_border(item.style)
    assert not panel.switch("border").isChecked() and panel.switch("fill").isChecked()
    assert not visible(panel, "size") and panel._line_row.isHidden()  # there's no line to style
    assert visible(panel, "fill")
    click(panel.switch("border"))
    assert has_border(item.style) and visible(panel, "size") and item.style.width == 6.0


def test_only_shapes_offer_the_switch(qapp):
    panel = PropertiesPanel()
    for kind in ("arrow", "text", "callout", "blur", "magnify"):
        panel.load(kind, Style(), has_selection=True)
        assert not row_shown(panel, "border")


# --- quick styles ---------------------------------------------------------------------------
def test_quick_styles_know_about_the_border(qapp):
    assert all(changes_for("rect", q)["border"] for q in QUICK_STYLES)  # they're drawn with one
    bare = Style(color=RED, fill=True, border=False, shadow=False)
    assert not saved_styles.same_look("rect", bare, bare.with_changes(border=True))
    assert describe("rect", bare) == "Red, no border, filled"


@pytest.mark.parametrize("kind", ["rect", "ellipse"])
def test_a_saved_style_is_pictured_without_its_border(qapp, kind):
    def picture(style):
        image = QImage(48, 32, QImage.Format_ARGB32)
        image.fill(QColor("white"))
        p = QPainter(image)
        paint_sample(p, QRectF(0, 0, 48, 32), kind, style)
        p.end()
        return image
    look = Style(color=RED, width=8, fill=True, fill_color=BLUE, fill_opacity=100)
    assert close(picture(look).pixelColor(4, 16), QColor(RED), tolerance=60)
    bare = picture(look.with_changes(border=False))
    assert close(bare.pixelColor(6, 16), QColor(BLUE)) and close(bare.pixelColor(24, 16), QColor(BLUE))
    white = picture(look.with_changes(border=False, fill_color="#ffffff"))  # on a white tile: still visible
    assert any(white.pixelColor(x, 16).lightness() < 200 for x in range(48))
