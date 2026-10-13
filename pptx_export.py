"""Render Matplotlib figures as editable PowerPoint shapes and text.

Coordinates and font sizes are taken from the unscaled figure, in points.
Raster artists remain pictures; math expressions are vector outlines.
"""
from io import BytesIO
import math

import numpy as np
from matplotlib.backend_bases import RendererBase
from matplotlib.backends.backend_agg import RendererAgg
from matplotlib.path import Path
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt


def _node(tag, **attributes):
    element = OxmlElement(tag)
    for key, value in attributes.items():
        element.set(key, str(value))
    return element


def _color(parent, rgba, alpha=1.0):
    color = _node('a:srgbClr', val=''.join(f'{round(float(c)*255):02X}' for c in rgba[:3]))
    opacity = float(rgba[3]) if len(rgba) > 3 else 1.0
    if opacity * alpha < 1.0:
        color.append(_node('a:alpha', val=round(opacity * alpha * 100000)))
    parent.append(color)


class PowerPointRenderer(RendererBase):
    def __init__(self, slide, width, height):
        super().__init__()
        self.slide = slide
        self.width, self.height = width, height
        self._groups = []
        self.metrics = RendererAgg(max(1, int(width)), max(1, int(height)), 72)

    def open_group(self, s, gid=None):
        self._groups.append((s, {shape.shape_id for shape in self.slide.shapes}))

    def close_group(self, s):
        name, before = self._groups.pop()
        if name == 'legend':
            shapes = [shape for shape in self.slide.shapes if shape.shape_id not in before]
            if shapes:
                group = self.slide.shapes.add_group_shape(shapes)
                group.name = 'Legend'

    def points_to_pixels(self, points):
        return points

    def get_canvas_width_height(self):
        return self.width, self.height

    def get_text_width_height_descent(self, s, prop, ismath):
        return self.metrics.get_text_width_height_descent(s, prop, ismath)

    def draw_path(self, gc, path, transform, rgbFace=None):
        transformed = transform.transform_path(path)
        clip = gc.get_clip_rectangle()
        clip_path, clip_transform = gc.get_clip_path()
        if clip_path is not None:
            clip = clip_transform.transform_path(clip_path).get_extents()
        if clip is not None and rgbFace is not None:
            transformed = transformed.clip_to_bbox(clip)
        # Polygon clipping implicitly closes a polyline; use segment clipping
        # for unfilled lines so no spurious closing stroke is introduced.
        commands = list(transformed.iter_segments(
            curves=True, simplify=False,
            clip=clip.extents if clip is not None and rgbFace is None else None))
        if not commands:
            return
        # Measure the actual serialized path, not the original off-axis data.
        # Segment clipping can leave a trailing move-to outside the axes; it
        # paints nothing and must not enlarge PowerPoint's selection rectangle.
        visible_commands = []
        pending_move = None
        for vertices, code in commands:
            if code == Path.MOVETO:
                pending_move = (vertices, code)
                continue
            if code == Path.STOP:
                continue
            if pending_move is not None:
                visible_commands.append(pending_move)
                pending_move = None
            visible_commands.append((vertices, code))
        commands = visible_commands
        if not commands:
            return
        vertices, codes = [], []
        for points, code in commands:
            pairs = np.asarray(points).reshape(-1, 2)
            vertices.extend(pairs)
            codes.extend([code] * len(pairs))
        bounds = Path(np.asarray(vertices), np.asarray(codes)).get_extents()
        if not np.all(np.isfinite(bounds.extents)):
            return
        left, top = bounds.x0, self.height - bounds.y1
        width, height = max(bounds.width, .001), max(bounds.height, .001)
        shape = self.slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(left), Pt(top), Pt(width), Pt(height))
        shape.name = 'Graph vector'
        # Avoid the template theme's default shadow/effects on graph shapes.
        style = shape._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}style')
        if style is not None:
            shape._element.remove(style)
        props = shape._element.spPr
        for child in list(props):
            if child.tag.endswith('}prstGeom'):
                props.remove(child)
        geometry = _node('a:custGeom')
        for tag in ['a:avLst', 'a:gdLst', 'a:ahLst', 'a:cxnLst']:
            geometry.append(_node(tag))
        geometry.append(_node('a:rect', l='0', t='0', r='r', b='b'))
        paths = _node('a:pathLst')
        vector = _node('a:path', w=max(1, round(width*12700)), h=max(1, round(height*12700)),
                       fill='norm' if rgbFace is not None else 'none', stroke='1')
        def point(x, y):
            return _node('a:pt', x=round((x-left)*12700), y=round((self.height-y-top)*12700))
        for vertices, code in commands:
            if code == Path.CLOSEPOLY:
                vector.append(_node('a:close'))
                continue
            tag = {Path.MOVETO:'a:moveTo', Path.LINETO:'a:lnTo',
                   Path.CURVE3:'a:quadBezTo', Path.CURVE4:'a:cubicBezTo'}.get(code)
            if tag is None:
                continue
            command = _node(tag)
            for x, y in np.asarray(vertices).reshape(-1, 2):
                command.append(point(x, y))
            vector.append(command)
        paths.append(vector)
        geometry.append(paths)
        props.insert(1, geometry)
        shape.fill.background()
        alpha = gc.get_alpha() if gc.get_forced_alpha() else 1.0
        if rgbFace is not None:
            for child in list(props):
                if child.tag.endswith('}noFill'):
                    props.remove(child)
            fill = _node('a:solidFill')
            _color(fill, rgbFace, alpha)
            props.insert(2, fill)
        shape.line.fill.background()
        line = props.get_or_add_ln()
        line.set('w', str(round(gc.get_linewidth()*12700)))
        line.set('cap', {'round':'rnd', 'projecting':'sq', 'butt':'flat'}.get(gc.get_capstyle(), 'flat'))
        if gc.get_linewidth() > 0:
            for child in list(line):
                line.remove(child)
            fill = _node('a:solidFill')
            _color(fill, gc.get_rgb(), alpha)
            line.append(fill)
            offset, dashes = gc.get_dashes()
            if dashes:
                dash = _node('a:custDash')
                values = list(dashes)
                if len(values) % 2:
                    values *= 2
                for d, space in zip(values[::2], values[1::2]):
                    dash.append(_node('a:ds', d=max(1,round(d/gc.get_linewidth()*100000)),
                                      sp=max(1,round(space/gc.get_linewidth()*100000))))
                line.append(dash)
            line.append(_node({'round':'a:round', 'bevel':'a:bevel'}.get(gc.get_joinstyle(),'a:miter')))
        hatch = gc.get_hatch()
        if hatch:
            # PowerPoint's built-in hatch fills retain editable shape geometry.
            for child in list(props):
                if child.tag.endswith('}solidFill') or child.tag.endswith('}noFill'):
                    props.remove(child)
            pattern = _node('a:pattFill', prst=('diagCross' if 'x' in hatch else 'cross' if '+' in hatch else
                'ltDnDiag' if '\\' in hatch else 'ltUpDiag' if '/' in hatch else
                'ltHorz' if '-' in hatch else 'ltVert' if '|' in hatch else 'pct10'))
            fg, bg = _node('a:fgClr'), _node('a:bgClr')
            _color(fg, gc.get_hatch_color(), alpha)
            _color(bg, rgbFace if rgbFace is not None else (1,1,1,1), alpha)
            pattern.extend([fg,bg])
            props.insert(2,pattern)

    def draw_text(self, gc, x, y, s, prop, angle, ismath=False, mtext=None):
        if not s:
            return
        if ismath:
            outline = TextPath((0,0), s, prop=prop, usetex=False)
            outline_gc = self.new_gc()
            outline_gc.copy_properties(gc)
            outline_gc.set_linewidth(0)
            self.draw_path(outline_gc, outline, Affine2D().rotate_deg(angle).translate(x,self.height-y), gc.get_rgb())
            return
        width, height, descent = self.get_text_width_height_descent(s, prop, False)
        # draw_text's (x,y) is the left baseline in top-origin coordinates.
        # Preserve the glyph-box center and give PPT an explicit centered box.
        theta = math.radians(angle)
        cx = x + width/2*math.cos(theta) - (height/2-descent)*math.sin(theta)
        cy = y - width/2*math.sin(theta) - (height/2-descent)*math.cos(theta)
        box_width = max(width, .5)
        box_height = max(height, .5)
        shape = self.slide.shapes.add_textbox(Pt(cx-box_width/2),Pt(cy-box_height/2),Pt(box_width),Pt(box_height))
        shape.name = 'Graph text: ' + s
        shape.rotation = -angle % 360
        frame = shape.text_frame
        frame.clear()
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        frame.auto_size = MSO_AUTO_SIZE.NONE
        frame.word_wrap = False
        # PPT can render the line in a glyph-sized box without enlarging the
        # selection bounds. Retain the original center and allow text overflow.
        frame._txBody.bodyPr.set('vertOverflow', 'overflow')
        frame._txBody.bodyPr.set('horzOverflow', 'overflow')
        paragraph = frame.paragraphs[0]
        paragraph.alignment = PP_ALIGN.CENTER
        paragraph.space_before = paragraph.space_after = Pt(0)
        paragraph.line_spacing = 1.0
        run = paragraph.add_run()
        run.text = s
        font = run.font
        from matplotlib.font_manager import findfont, get_font
        font.name = get_font(findfont(prop)).family_name
        font.size = Pt(prop.get_size_in_points())
        font.bold = prop.get_weight() in ['bold','heavy','black','semibold','demibold'] or (
            isinstance(prop.get_weight(), (float,int)) and prop.get_weight() >= 600)
        font.italic = prop.get_style() in ['italic','oblique']
        font.color.rgb = RGBColor(*(round(c*255) for c in gc.get_rgb()[:3]))

    def draw_image(self, gc, x, y, im, transform=None):
        stream = BytesIO()
        # Matplotlib passes image data in bottom-up order to renderers.
        Image.fromarray(np.asarray(im)[::-1].astype('uint8')).save(stream,format='PNG')
        stream.seek(0)
        height,width = im.shape[:2]
        self.slide.shapes.add_picture(stream,Pt(x),Pt(self.height-y-height),Pt(width),Pt(height))


def export_figure_pptx(figure, output, transparent=False):
    """Export a one-slide presentation at the figure's physical canvas size."""
    original_dpi = figure.dpi
    patch_visible = figure.patch.get_visible()
    patches = [figure.patch, *(axis.patch for axis in figure.axes)]
    colors = [(patch, patch.get_facecolor(), patch.get_edgecolor()) for patch in patches]
    try:
        figure.set_dpi(72)
        width,height = figure.get_size_inches()*72
        # PowerPoint permits slide dimensions from 1 to 56 inches.
        if not (72 <= width <= 4032 and 72 <= height <= 4032):
            raise ValueError('PPTX canvas width and height must be between 2.54 and 142.24 cm.')
        presentation = Presentation()
        presentation.slide_width, presentation.slide_height = Pt(width),Pt(height)
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        if transparent:
            for patch in patches:
                patch.set_facecolor('none')
                patch.set_edgecolor('none')
        # The canvas background is a slide property, not an oversized shape
        # included when selecting/copying the graph body.
        if not transparent:
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = RGBColor(
                *(round(c*255) for c in figure.get_facecolor()[:3]))
        figure.patch.set_visible(False)
        renderer = PowerPointRenderer(slide,width,height)
        figure.draw(renderer)
        body_rect = getattr(figure, '_graph_maker_body_rect_inches',
                            (0, 0, width/72, height/72))
        bx, by, bw, bh = body_rect
        left, top, body_width, body_height = (round(bx*914400),
            round((height/72-by-bh)*914400), round(bw*914400), round(bh*914400))
        body_shapes = [shape for shape in slide.shapes if shape.name != 'Legend']
        if body_shapes:
            frame = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,
                left, top, body_width, body_height)
            frame.name = 'Graph body size'
            frame.fill.background()
            frame.line.fill.background()
            style = frame._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}style')
            if style is not None:
                frame._element.remove(style)
            group = slide.shapes.add_group_shape([frame, *body_shapes])
            group.name = 'Graph body'
            # Keep the children in the same physical coordinates (no scaling),
            # but give the group exactly the user-specified body dimensions.
            transform = group._element.grpSpPr.xfrm
            transform.off.x = transform.chOff.x = left
            transform.off.y = transform.chOff.y = top
            transform.ext.cx = transform.chExt.cx = body_width
            transform.ext.cy = transform.chExt.cy = body_height
        presentation.save(str(output))
    finally:
        figure.patch.set_visible(patch_visible)
        figure.set_dpi(original_dpi)
        for patch, face, edge in colors:
            patch.set_facecolor(face)
            patch.set_edgecolor(edge)
