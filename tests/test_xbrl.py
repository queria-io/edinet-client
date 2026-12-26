import io
import zipfile

import edinet_client as edinet

INSTANCE = """<?xml version="1.0" encoding="UTF-8"?>
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:jppfs_cor="http://example.com/jppfs/2025-11-01"
  xmlns:own="http://example.com/own">
  <xbrli:context id="Prior_NonConsolidated">
    <xbrli:entity><xbrli:identifier scheme="x">E00000-000</xbrli:identifier></xbrli:entity>
    <xbrli:period><xbrli:startDate>2025-04-01</xbrli:startDate><xbrli:endDate>2026-03-31</xbrli:endDate></xbrli:period>
    <xbrli:scenario><xbrldi:explicitMember dimension="jppfs_cor:Axis">jppfs_cor:Member</xbrldi:explicitMember></xbrli:scenario>
  </xbrli:context>
  <xbrli:context id="Instant"><xbrli:period><xbrli:instant>2026-03-31</xbrli:instant></xbrli:period></xbrli:context>
  <xbrli:unit id="JPY"><xbrli:measure>iso4217:JPY</xbrli:measure></xbrli:unit>
  <jppfs_cor:NetSales contextRef="Prior_NonConsolidated" unitRef="JPY" decimals="-6">1000000</jppfs_cor:NetSales>
  <own:Original contextRef="Instant" unitRef="JPY" decimals="0" xsi:nil="true"/>
  <own:TextBlock contextRef="Instant">&lt;p&gt;text&lt;/p&gt;</own:TextBlock>
</xbrli:xbrl>""".encode()

LABELS = (
    '<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">'
    '<link:labelLink><link:loc xlink:href="x.xsd#jpcrp030000-asr_E00000-000_FooMember" xlink:label="foo"/>'
    '<link:label xlink:label="name" xlink:role="http://www.xbrl.org/2003/role/label" xml:lang="ja">フー事業</link:label>'
    '<link:labelArc xlink:from="foo" xlink:to="name"/><link:labelArc xlink:from="missing" xlink:to="name"/>'
    "</link:labelLink></link:linkbase>"
).encode()
LABEL = ("jpcrp030000-asr_E00000-000:FooMember", "http://www.xbrl.org/2003/role/label", "ja", "フー事業")


def make_zip(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_read_instance():
    filing = edinet.read_instance(INSTANCE)
    assert filing.namespaces["jppfs_cor"] == "http://example.com/jppfs/2025-11-01"
    assert filing.contexts == {
        "Prior_NonConsolidated": ("2025-04-01", "2026-03-31", None, (("jppfs_cor:Axis", "jppfs_cor:Member"),)),
        "Instant": (None, None, "2026-03-31", ()),
    }
    assert filing.facts == [
        ("jppfs_cor:NetSales", "Prior_NonConsolidated", "JPY", "-6", False, "1000000"),
        ("own:Original", "Instant", "JPY", "0", True, None),
        ("own:TextBlock", "Instant", None, None, False, "<p>text</p>"),
    ]


def test_read_labels_skips_arcs_without_an_element():
    assert edinet.read_labels(LABELS) == [LABEL]


def test_read_filing_leaves_out_the_audit_report():
    raw = make_zip(
        {
            "XBRL/AuditDoc/audit.xbrl": b"not read",
            "XBRL/PublicDoc/body.xbrl": INSTANCE,
            "XBRL/PublicDoc/body_lab.xml": LABELS,
            "XBRL/PublicDoc/body_pre.xml": b"not read",
        }
    )
    filing = edinet.read_filing(raw)
    assert (len(filing.facts), filing.labels) == (3, [LABEL])


def test_read_filing_without_an_instance():
    assert edinet.read_filing(make_zip({"XBRL/AuditDoc/audit.xbrl": b""})) is None
