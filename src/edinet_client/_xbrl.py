"""Read XBRL instances and label linkbases as they are written."""

import io
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from typing import NamedTuple

XBRLI = "{http://www.xbrl.org/2003/instance}"
XBRLDI = "{http://xbrl.org/2006/xbrldi}"
LINK = "{http://www.xbrl.org/2003/linkbase}"
XLINK = "{http://www.w3.org/1999/xlink}"
XSI_NIL = "{http://www.w3.org/2001/XMLSchema-instance}nil"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

BODY = "XBRL/PublicDoc/"
LABEL_FILES = ("_lab.xml", "_lab-en.xml")
_NOT_FACTS = {"context", "unit", "schemaRef", "roleRef", "arcroleRef", "footnoteLink"}


class Context(NamedTuple):
    """The period of a value, and its dimensions as (axis, member) pairs."""

    start: str | None
    end: str | None
    instant: str | None
    members: tuple[tuple[str, str], ...]


class Fact(NamedTuple):
    """One value. ``value`` is the text of the XBRL, HTML for a text block."""

    element_id: str
    context_id: str
    unit_id: str | None
    decimals: str | None
    is_nil: bool
    value: str | None


class Label(NamedTuple):
    """A name of an element, for one role and language."""

    element_id: str
    role: str
    lang: str
    label: str


@dataclass(frozen=True)
class Filing:
    """What a filing's XBRL holds. ``facts`` keep the order of the document."""

    namespaces: dict[str, str] = field(default_factory=dict)  # prefix -> URI
    contexts: dict[str, Context] = field(default_factory=dict)  # context ID -> context
    facts: list[Fact] = field(default_factory=list)
    labels: list[Label] = field(default_factory=list)  # of the company's own elements


def _text(element: ET.Element, path: str) -> str | None:
    found = element.find(path)
    return found.text.strip() if found is not None and found.text else None


def _context(element: ET.Element) -> Context:
    start, end, instant = (_text(element, f"{XBRLI}period/{XBRLI}{name}") for name in ("startDate", "endDate", "instant"))
    members = tuple(
        (member.get("dimension", ""), (member.text or "").strip()) for member in element.iter(f"{XBRLDI}explicitMember")
    )
    return Context(start, end, instant, members)


def _fact(element: ET.Element, prefixes: dict[str, str]) -> Fact:
    uri, _, name = element.tag.removeprefix("{").rpartition("}")
    return Fact(
        element_id=f"{prefixes.get(uri, uri)}:{name}",
        context_id=element.get("contextRef", ""),
        unit_id=element.get("unitRef"),
        decimals=element.get("decimals"),
        is_nil=element.get(XSI_NIL) in ("true", "1"),
        value=element.text,
    )


def read_instance(instance: bytes) -> Filing:
    """Read an XBRL instance (an ``.xbrl`` file)."""
    prefixes: dict[str, str] = {}  # URI -> prefix
    contexts: dict[str, Context] = {}
    facts: list[Fact] = []
    depth = 0
    for event, item in ET.iterparse(io.BytesIO(instance), events=("start-ns", "start", "end")):
        if event == "start-ns":
            prefix, uri = item
            prefixes.setdefault(uri, prefix)
        elif event == "start":
            depth += 1
        else:
            depth -= 1
            if depth != 1:  # Only the children of the root.
                continue
            name = item.tag.rpartition("}")[2]
            if name == "context":
                contexts[item.get("id", "")] = _context(item)
            elif name not in _NOT_FACTS:
                facts.append(_fact(item, prefixes))
            item.clear()
    return Filing({prefix: uri for uri, prefix in prefixes.items()}, contexts, facts)


def _element_id(href: str) -> str:
    """``...xsd#jpcrp_cor_NetSales`` -> ``jpcrp_cor:NetSales``. Element names hold no underscore."""
    prefix, _, name = href.rpartition("#")[2].rpartition("_")
    return f"{prefix}:{name}"


def read_labels(linkbase: bytes) -> list[Label]:
    """Read a label linkbase (``*_lab.xml``, ``*_lab-en.xml``)."""
    found: list[Label] = []
    for link in ET.fromstring(linkbase).iter(f"{LINK}labelLink"):
        elements = {
            loc.get(f"{XLINK}label", ""): _element_id(loc.get(f"{XLINK}href", "")) for loc in link.iter(f"{LINK}loc")
        }
        labels: dict[str, list[ET.Element]] = {}
        for label in link.iter(f"{LINK}label"):
            labels.setdefault(label.get(f"{XLINK}label", ""), []).append(label)
        found += [
            Label(
                elements[arc.get(f"{XLINK}from", "")],
                label.get(f"{XLINK}role", ""),
                label.get(XML_LANG, ""),
                (label.text or "").strip(),
            )
            for arc in link.iter(f"{LINK}labelArc")
            if arc.get(f"{XLINK}from", "") in elements
            for label in labels.get(arc.get(f"{XLINK}to", ""), [])
        ]
    return found


def read_filing(raw: bytes) -> Filing | None:
    """Read the ZIP of ``Client.download(doc_id)``: the main document, without the audit report.

    None when the ZIP holds no instance.
    """
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = [name for name in archive.namelist() if name.startswith(BODY)]
        instance = next((name for name in names if name.endswith(".xbrl")), None)
        if instance is None:
            return None
        filing = read_instance(archive.read(instance))
        labels = [label for name in names if name.endswith(LABEL_FILES) for label in read_labels(archive.read(name))]
    return Filing(filing.namespaces, filing.contexts, filing.facts, labels)
