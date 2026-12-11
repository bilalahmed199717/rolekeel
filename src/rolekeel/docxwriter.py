"""A small Word (.docx) writer for one-column documents that screening systems and people can both read.

Real styles (Title, Heading 1, Heading 2, List Bullet), real list numbering, one font per template, no tables, text
boxes, columns, headers or images. The same blocks always give the same bytes.

A block is (kind, text) or (kind, text, right): kind is "name", "contact", "heading", "entry", "bullet", "text",
"org" (the employer under a job), "body" (a letter paragraph), "dateline", "recipient", "subject", "closing",
"signature" or "enclosure"; `right` is set at the right margin of the same line (a period), or on the
next line when the two would not fit beside each other.
"""
import io
import re
import zipfile
from xml.sax.saxutils import escape

# sizes in half points; page measures in twentieths of a point
TEMPLATES = {
    "classic": {"font": "Cambria", "accent": "000000", "name_size": 36, "name_align": "center", "caps": False,
                "rule": "404040"},
    "modern": {"font": "Calibri", "accent": "1F4E79", "name_size": 44, "name_align": "left", "caps": True,
               "rule": "1F4E79"},
}
PAPERS = {"a4": (11906, 16838), "letter": (12240, 15840)}
MARGIN = 1077  # 19 mm

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml"
_STYLES = {"name": "Title", "contact": "Subtitle", "heading": "Heading1", "entry": "Heading2", "bullet": "ListBullet",
           "text": "Normal", "body": "BodyText", "subject": "Subject", "org": "Organisation", "dateline": "Date",
           "recipient": "Recipient", "closing": "Closing", "signature": "Signature", "enclosure": "Enclosure"}
_MARKED = re.compile(r"(\[Your own words[^\]]*\])")  # highlighted, so that it cannot be overlooked
SHARED_LINE = 70  # characters; a right tab after a longer heading can push the period off the page


def _clean(text):
    return escape(re.sub("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]", "", str(text)))


def _text(text):
    return f'<w:t xml:space="preserve">{_clean(text)}</w:t>'


def _paragraph(block, spaced=False):
    kind, text, right = (*block, "")[:3]
    if right and len(text) + len(right) > SHARED_LINE:
        return _paragraph((kind, text)) + _paragraph(("text", right))
    yellow = '<w:rPr><w:highlight w:val="yellow"/></w:rPr>'
    runs = "".join(f"<w:r>{yellow if n % 2 else ''}{_text(part)}</w:r>"
                   for n, part in enumerate(_MARKED.split(text)) if part)
    if right:
        plain = '<w:rPr><w:b w:val="0"/></w:rPr>'
        runs += f"<w:r>{plain}<w:tab/></w:r><w:r>{plain}{_text(right)}</w:r>"
    gap = '<w:spacing w:before="160"/>' if spaced else ""
    return f'<w:p><w:pPr><w:pStyle w:val="{_STYLES[kind]}"/>{gap}</w:pPr>{runs}</w:p>'


def _body(blocks):
    """The paragraphs; a letter paragraph that follows a list gets the space the list's last line does not give."""
    after = [None, *(b[0] for b in blocks)]
    return "".join(_paragraph(block, before == "bullet" and block[0] == "body") for before, block in zip(after, blocks))


def _style(key, name, paragraph="", run="", based="Normal"):
    default = "" if based else ' w:default="1"'
    parent = f'<w:basedOn w:val="{based}"/><w:next w:val="Normal"/>' if based else ""
    return (f'<w:style w:type="paragraph" w:styleId="{key}"{default}><w:name w:val="{name}"/>{parent}<w:qFormat/>'
            f'<w:pPr>{paragraph}</w:pPr><w:rPr>{run}</w:rPr></w:style>')


def _styles(look, width, language=""):
    font, accent = look["font"], look["accent"]
    fonts = f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/>'
    centred = f'<w:jc w:val="{look["name_align"]}"/>'
    rule = f'<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="2" w:color="{look["rule"]}"/></w:pBdr>'
    return (f'{_HEAD}<w:styles xmlns:w="{_W}"><w:docDefaults><w:rPrDefault><w:rPr>{fonts}<w:sz w:val="21"/>'
            '<w:szCs w:val="21"/>' + (f'<w:lang w:val="{language}"/>' if language else "")
            + '</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
            '<w:spacing w:after="60" w:line="247" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
            + _style("Normal", "Normal", based="")
            + _style("Title", "Title", f'<w:spacing w:after="40"/>{centred}',
                     f'<w:b/><w:color w:val="{accent}"/><w:sz w:val="{look["name_size"]}"/>')
            + _style("Subtitle", "Subtitle", f'<w:spacing w:after="160"/>{centred}', '<w:sz w:val="19"/>')
            + _style("Heading1", "heading 1",
                     f'<w:keepNext/>{rule}<w:spacing w:before="220" w:after="100"/><w:outlineLvl w:val="0"/>',
                     f'<w:b/>{"<w:caps/>" if look["caps"] else ""}<w:color w:val="{accent}"/><w:sz w:val="24"/>')
            + _style("Heading2", "heading 2",
                     f'<w:keepNext/><w:tabs><w:tab w:val="right" w:pos="{width}"/></w:tabs>'
                     '<w:spacing w:before="100" w:after="30"/><w:outlineLvl w:val="1"/>',
                     '<w:b/><w:sz w:val="21"/>')
            + _style("BodyText", "Body Text", '<w:spacing w:after="160"/>')
            + _style("ListBullet", "List Bullet",
                     '<w:numPr><w:numId w:val="1"/></w:numPr><w:spacing w:after="20"/>')
            + _style("Organisation", "Organisation", '<w:keepNext/><w:spacing w:after="30"/>')
            + _style("Date", "Date", '<w:spacing w:before="120" w:after="120"/><w:jc w:val="right"/>')
            + _style("Recipient", "Recipient", '<w:spacing w:after="0"/>')
            + _style("Subject", "Subject", '<w:keepNext/><w:spacing w:before="360" w:after="240"/>', "<w:b/>")
            + _style("Closing", "Closing", '<w:keepNext/><w:spacing w:before="120" w:after="600"/>')
            + _style("Signature", "Signature", '<w:keepNext/>')
            + _style("Enclosure", "Enclosure", '<w:spacing w:before="240"/>', '<w:sz w:val="19"/>')
            + "</w:styles>")


_NUMBERING = (f'{_HEAD}<w:numbering xmlns:w="{_W}"><w:abstractNum w:abstractNumId="0">'
              '<w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/>'
              '<w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/>'
              '<w:pPr><w:ind w:left="357" w:hanging="357"/></w:pPr></w:lvl></w:abstractNum>'
              '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>')


def document(blocks, template="classic", paper="a4", title="", language=""):
    """-> the bytes of the .docx. `template` and `paper` are keys of TEMPLATES and PAPERS; `language`
    (such as "de-DE") sets the proofing language."""
    look, (width, height) = TEMPLATES[template], PAPERS[paper]
    overrides = {"/word/document.xml": f"{_TYPE}.document.main+xml", "/word/styles.xml": f"{_TYPE}.styles+xml",
                 "/word/numbering.xml": f"{_TYPE}.numbering+xml",
                 "/docProps/core.xml": "application/vnd.openxmlformats-package.core-properties+xml"}
    parts = {
        "[Content_Types].xml":
            f'{_HEAD}<Types xmlns="{_PACKAGE}/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            + "".join(f'<Override PartName="{k}" ContentType="{v}"/>' for k, v in overrides.items()) + "</Types>",
        "_rels/.rels":
            f'{_HEAD}<Relationships xmlns="{_PACKAGE}/relationships">'
            f'<Relationship Id="rId1" Type="{_OFFICE}/officeDocument" Target="word/document.xml"/>'
            f'<Relationship Id="rId2" Type="{_PACKAGE}/relationships/metadata/core-properties" '
            'Target="docProps/core.xml"/></Relationships>',
        "docProps/core.xml":
            f'{_HEAD}<cp:coreProperties xmlns:cp="{_PACKAGE}/metadata/core-properties" '
            f'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{_clean(title)}</dc:title></cp:coreProperties>',
        "word/_rels/document.xml.rels":
            f'{_HEAD}<Relationships xmlns="{_PACKAGE}/relationships">'
            f'<Relationship Id="rId1" Type="{_OFFICE}/styles" Target="styles.xml"/>'
            f'<Relationship Id="rId2" Type="{_OFFICE}/numbering" Target="numbering.xml"/></Relationships>',
        "word/styles.xml": _styles(look, width - 2 * MARGIN, language),
        "word/numbering.xml": _NUMBERING,
        "word/document.xml":
            f'{_HEAD}<w:document xmlns:w="{_W}"><w:body>{_body(blocks)}'
            f'<w:sectPr><w:pgSz w:w="{width}" w:h="{height}"/><w:pgMar w:top="{MARGIN}" w:right="{MARGIN}" '
            f'w:bottom="{MARGIN}" w:left="{MARGIN}" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr>'
            '</w:body></w:document>',
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in parts.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, text.encode("utf-8"))
    return buffer.getvalue()
