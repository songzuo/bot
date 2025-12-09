from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

def set_cn_font(run, name, size_pt, bold=False):
    run.font.name = name
    run._element.rPr.rFonts.set(qn('w:eastAsia'), name)
    run.font.size = Pt(size_pt)
    run.bold = bold

def add_cn_paragraph(doc, text, name, size_pt, align=None, bold=False):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    r = p.add_run(text)
    set_cn_font(r, name, size_pt, bold)
    return p

def main():
    doc = Document()
    add_cn_paragraph(doc, '婚姻状况声明', 'SimHei', 22, WD_ALIGN_PARAGRAPH.CENTER, True)
    doc.add_paragraph()
    add_cn_paragraph(doc, '姓 名: ', 'SimSun', 14)
    add_cn_paragraph(doc, '证件类型: ', 'SimSun', 14)
    add_cn_paragraph(doc, '身份证号码: ', 'SimSun', 14)
    add_cn_paragraph(doc, '居住地址: ', 'SimSun', 14)
    add_cn_paragraph(doc, '联系电话: ', 'SimSun', 14)
    doc.add_paragraph()
    add_cn_paragraph(doc, '承诺声明: 我保证本人截止 年  月  日因 □（未婚、离婚、丧偶）而单身，声明内容真实、可靠、完整，如有虚假，愿承担相应法律责任。', 'SimSun', 14)
    doc.add_paragraph()
    add_cn_paragraph(doc, '承诺声明人:      （签字、手印）', 'SimSun', 14, WD_ALIGN_PARAGRAPH.RIGHT)
    add_cn_paragraph(doc, '年    月    日', 'SimSun', 14, WD_ALIGN_PARAGRAPH.RIGHT)
    doc.save('婚姻状况声明.docx')

if __name__ == '__main__':
    main()

