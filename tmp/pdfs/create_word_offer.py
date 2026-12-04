from pathlib import Path
from html.parser import HTMLParser

from docx import Document
from docx.shared import Mm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from reportlab.platypus import Paragraph, Table, PageBreak, Spacer


ROOT = Path('/Users/teodor/Documents/ChatGPT/Aether Applied')
namespace = {}
source = (ROOT / 'tmp/pdfs/create_branded_offers.py').read_text()
exec(source.split('ltp_text = render')[0], namespace)
document = Document()
section = document.sections[0]
section.page_width = Mm(210)
section.page_height = Mm(297)
section.top_margin = Mm(26)
section.bottom_margin = Mm(22)
section.left_margin = Mm(19)
section.right_margin = Mm(19)
for style_name in ['Normal', 'Title', 'Subtitle', 'Heading 1']:
    style = document.styles[style_name]
    style.font.name = 'Arial'
    style.font.color.rgb = RGBColor.from_string('17191C')
    for border in style.element.xpath('./w:pPr/w:pBdr'):
        border.getparent().remove(border)
normal = document.styles['Normal']
normal.font.size = Pt(10.5)
normal.paragraph_format.space_after = Pt(7)
normal.paragraph_format.line_spacing = 1.12
document.styles['Title'].font.size = Pt(27)
document.styles['Title'].font.bold = True
document.styles['Subtitle'].font.size = Pt(11)
document.styles['Subtitle'].font.italic = False
document.styles['Subtitle'].font.color.rgb = RGBColor.from_string('66696F')
heading_style = document.styles['Heading 1']
heading_style.font.size = Pt(12)
heading_style.font.bold = True
heading_style.paragraph_format.space_before = Pt(12)
heading_style.paragraph_format.space_after = Pt(6)


class RichText(HTMLParser):
    def __init__(self, paragraph):
        super().__init__()
        self.paragraph = paragraph
        self.bold = None

    def handle_starttag(self, tag, attrs):
        if tag == 'b':
            self.bold = True
        elif tag == 'br':
            self.paragraph.add_run().add_break()

    def handle_endtag(self, tag):
        if tag == 'b':
            self.bold = None

    def handle_data(self, data):
        self.paragraph.add_run(data).bold = self.bold


def fill(paragraph, content):
    RichText(paragraph).feed(content)


def shade(cell, colour):
    element = OxmlElement('w:shd')
    element.set(qn('w:fill'), colour)
    cell._tc.get_or_add_tcPr().append(element)
    margins = OxmlElement('w:tcMar')
    for edge in ['top', 'left', 'bottom', 'right']:
        margin = OxmlElement(f'w:{edge}')
        margin.set(qn('w:w'), '140')
        margin.set(qn('w:type'), 'dxa')
        margins.append(margin)
    cell._tc.get_or_add_tcPr().append(margins)


header = section.header.paragraphs[0]
header.add_run('H. TIMANTTI').bold = True
header.add_run('    AUTOPESULA  /  TAMPERE')
header.paragraph_format.space_after = Pt(5)
footer = section.footer.paragraphs[0]
footer.add_run('HMD Autokorjaamo | Y-tunnus 3339714-7 | 045 220 6422')
for run in footer.runs:
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor.from_string('66696F')

for item in namespace['ltp']:
    if isinstance(item, PageBreak):
        document.add_page_break()
    elif isinstance(item, Spacer):
        continue
    elif isinstance(item, Paragraph):
        name = item.style.name
        style_name = {'title': 'Title', 'sub': 'Subtitle', 'heading': 'Heading 1'}.get(name, 'Normal')
        paragraph = document.add_paragraph(style=style_name)
        content = item.text.replace(' / ', ' ') if name in ['title', 'sub', 'heading'] else item.text
        fill(paragraph, content)
        if name == 'small':
            for run in paragraph.runs:
                run.font.size = Pt(8.5)
                run.font.color.rgb = RGBColor.from_string('66696F')
    elif isinstance(item, Table):
        rows = item._cellvalues
        word_table = document.add_table(rows=len(rows), cols=len(rows[0]))
        word_table.autofit = False
        for column_index, width in enumerate(item._colWidths):
            word_table.columns[column_index].width = Pt(width)
        for row_index, row in enumerate(rows):
            row_properties = word_table.rows[row_index]._tr.get_or_add_trPr()
            row_properties.append(OxmlElement('w:cantSplit'))
            for column_index, value in enumerate(row):
                cell = word_table.cell(row_index, column_index)
                paragraph = cell.paragraphs[0]
                paragraph.paragraph_format.space_after = Pt(0)
                fill(paragraph, value.text)
                dark = value.style.name in ['white', 'amount']
                shade(cell, '17191C' if dark else 'F5F5F5' if len(rows) == 2 else 'FFFFFF')
                for run in paragraph.runs:
                    run.font.size = Pt(25 if value.style.name == 'amount' else 9.5)
                    if dark:
                        run.font.color.rgb = RGBColor(255, 255, 255)
                        run.bold = True
        document.add_paragraph().paragraph_format.space_after = Pt(0)

document.core_properties.title = 'Pesupalvelutarjous LTP Logistics'
document.core_properties.author = 'HMD Autokorjaamo'
output = ROOT / 'output/docx/h-timantti-ltp-logistics-tarjous.docx'
output.parent.mkdir(parents=True, exist_ok=True)
document.save(output)
print(output)
