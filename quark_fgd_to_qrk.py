#!/usr/bin/env python3

import re
import textwrap
from copy import deepcopy
from dataclasses import dataclass, field

@dataclass
class Property:
    name: str
    kind: str
    desc: str = ""
    default: str = ""
    choices: list = field(default_factory=list)
    flags: list = field(default_factory=list)


@dataclass
class Entity:
    name: str
    entity_type: str
    description: str

    bases: list = field(default_factory=list)

    bbox: str = ""
    models: list = field(default_factory=list)

    properties: list = field(default_factory=list)

@dataclass
class BaseClass:
    name: str
    bases: list = field(default_factory=list)
    properties: list = field(default_factory=list)


# --------------------------------------------------------
# utility
# --------------------------------------------------------

def extract_bracket_block(text, start):
    depth = 0
    pos = start

    while pos < len(text):
        if text[pos] == "[":
            depth += 1

        elif text[pos] == "]":
            depth -= 1

            if depth == 0:
                return text[start:pos + 1], pos + 1

        pos += 1

    return "", start


# --------------------------------------------------------
# property parser
# --------------------------------------------------------

def parse_properties(block):

    props = []

    lines = block.splitlines()
    i = 0

    while i < len(lines):

        line = lines[i].strip()

        m = re.match(
            r'([A-Za-z0-9_]+)\(([^)]*)\)',
            line
        )

        if not m:
            i += 1
            continue

        name = m.group(1)
        ptype = m.group(2).lower()

        desc_match = re.search(
            r':\s*"([^"]*)"',
            line
        )

        desc = desc_match.group(1) if desc_match else ""

        default_match = re.search(
            r':\s*"[^"]*"\s*:\s*([^=\[]+)',
            line
        )

        default = (
            default_match.group(1).strip()
            if default_match else ""
        )

        prop = Property(
            name=name,
            kind=ptype,
            desc=desc,
            default=default,
        )

        has_block = "=" in line
        
        if has_block:

            i += 1

            while i < len(lines):

                l = lines[i].strip()

                if l == "[":
                    i += 1
                    continue

                if l == "]":
                    break

                # encountered another property
                if re.match(
                    r'[A-Za-z0-9_]+\([^)]*\)',
                    l
                ):
                    i -= 1
                    break

                cm = re.match(
                    r'("?[^"]+"?|-?\d+)\s*:\s*"([^"]*)"',
                    l
                )

                if cm:

                    value = cm.group(1).strip().strip('"')
                    label = cm.group(2)

                    if ptype in ("flags", "flag"):
                        prop.flags.append((value, label))
                    else:
                        prop.choices.append((value, label))

                i += 1

        props.append(prop)

        i += 1

    return props

        


BASECLASS_RE = re.compile(
    r'@baseclass(.*?)=\s*([A-Za-z0-9_]+)',
    re.S
)


def parse_baseclasses(text):

    baseclasses = {}

    for m in BASECLASS_RE.finditer(text):

        extra = m.group(1)
        name = m.group(2)

        bc = BaseClass(name=name)

        # inherited baseclasses

        base_match = re.search(
            r'base\(([^)]*)\)',
            extra
        )

        if base_match:

            bc.bases = [
                x.strip()
                for x in base_match.group(1).split(",")
                if x.strip()
            ]

        # first try inline format:
        #
        # @baseclass = Angle [ angle(angle) : "Angle direction" ]

        line_end = text.find("\n", m.start())

        if line_end == -1:
            line_end = len(text)

        line_text = text[m.start():line_end]

        inline = re.search(
            r'\[(.*)\]',
            line_text
        )

        if inline:

            bc.properties = parse_properties(
                "[\n" + inline.group(1) + "\n]"
            )

        else:

            # normal multiline block

            pos = m.end()

            while pos < len(text) and text[pos].isspace():
                pos += 1

            if pos < len(text) and text[pos] == "[":

                block, _ = extract_bracket_block(
                    text,
                    pos
                )

                bc.properties = parse_properties(block)

        baseclasses[name] = bc

    return baseclasses
    
def get_base_properties(name, baseclasses):

    if name not in baseclasses:
        return []

    base = baseclasses[name]

    props = []

    for parent in base.bases:
        props.extend(
            get_base_properties(parent, baseclasses)
        )

    props.extend(
        deepcopy(base.properties)
    )

    return props


def dedupe_properties(props):

    seen = {}
    result = []

    for p in props:

        key = p.name.lower()

        if key not in seen:
            seen[key] = p
            result.append(p)
            continue

        existing = seen[key]

        # merge flag lists


        if p.flags:
            for flag in p.flags:
                if flag not in existing.flags:
                    existing.flags.append(flag)

        if p.choices:
            for choice in p.choices:
                if choice not in existing.choices:
                    existing.choices.append(choice)


    return result
    
# --------------------------------------------------------
# entity parser
# --------------------------------------------------------

ENTITY_RE = re.compile(
    r'@(PointClass|SolidClass)(.*?)=\s*([A-Za-z0-9_]+)\s*:\s*"([^"]*)"',
    re.S
)


def parse_entities(text):

    entities = []

    for m in ENTITY_RE.finditer(text):

        etype = "point" if m.group(1) == "PointClass" else "solid"
        extra = m.group(2)
        name = m.group(3)
        desc = m.group(4)

        ent = Entity(
            name=name,
            entity_type=etype,
            description=desc
        )
        
        base_match = re.search(
            r'base\(([^)]*)\)',
            extra
        )

        if base_match:

            ent.bases = [
                x.strip()
                for x in base_match.group(1).split(",")
                if x.strip()
            ]
            
        size = re.search(
            r'size\(([^,]+),\s*([^)]+)\)',
            extra
        )

        if size:

            mins = size.group(1).strip()
            maxs = size.group(2).strip()

            ent.bbox = f"{mins} {maxs}"

        studio = re.search(
            r'studio\("([^"]+)"\)',
            extra
        )

        if studio:

            ent.models = [
                x.strip()
                for x in studio.group(1).split(";")
                if x.strip()
            ]

        pos = m.end()

        while pos < len(text) and text[pos].isspace():
            pos += 1

        if pos < len(text) and text[pos] == "[":

            block, _ = extract_bracket_block(text, pos)

            ent.properties = parse_properties(block)

        entities.append(ent)

    return entities


# --------------------------------------------------------
# qrk generation
# --------------------------------------------------------

def emit_property(prop):

    if prop.flags:

        out = []

        for value, label in prop.flags:
            
            
            if value == "0":
                continue


            out.append(f'''
      {prop.name}: =
      {{
        Typ = "X{value}"
        Txt = "&"
        Cap = "{label}"
      }}
''')

        return "".join(out)

    if prop.choices:

        labels = [label for _, label in prop.choices]
        values = [value for value, _ in prop.choices]

        items_joined = '"$0D"'.join(labels)
        values_joined = '"$0D"'.join(values)

        return f'''
      {prop.name}: =
      {{
        Txt = "&"
        Hint = "{prop.desc}"
        Typ = "C"
        Items = "{items_joined}"
        Values = "{values_joined}"
      }}
'''

    return f'''
      {prop.name}: =
      {{
        Txt = "&"
        Hint = "{prop.desc}"
      }}
'''


def emit_form(entity):

    out = []

    out.append(f'''
{entity.name}:form =
{{
  help ="{entity.description}"
''')

    if entity.bbox:
        out.append(f"  bbox ='{entity.bbox}'\n")

    if entity.models:

        if len(entity.models) == 1:

            out.append(
                f'  mdl = "{entity.models[0]}"\n'
            )

        else:

            joined = '"$0D"'.join(entity.models)

            out.append(f'''
      model: =
      {{
        Txt = "&"
        Hint = "The model"
        Typ = "C"
        Items = "{joined}"
        Values = "{joined}"
      }}
    ''')

    for p in entity.properties:
        out.append(emit_property(p))

    out.append("}\n")

    return "".join(out)


# --------------------------------------------------------
# main
# --------------------------------------------------------

def get_folder(entity_name):

    if "_" in entity_name:
        return entity_name.split("_", 1)[0]

    return "misc"
    
def emit_toolbox_entity(entity):
    lines = []

    suffix = "e" if entity.entity_type == "point" else "b"

    lines.append(f"        {entity.name}:{suffix} =\n")
    lines.append("        {\n")

    if entity.entity_type == "point":
        lines.append('          origin = "0 0 0"\n')
    else:
        lines.append("          t_triggerpoly=!\n")

    lines.append(f'          ;desc = "{entity.description}"\n')

    for base in entity.bases:
        if base.lower() == "angle":
            lines.append('          angle = "360"\n')

    lines.append("        }\n")

    return "".join(lines)

with open("kingpin.fgd", "r", encoding="utf8") as f:
    text = f.read()

baseclasses = parse_baseclasses(text)

entities = parse_entities(text)

for ent in entities:

    inherited = []

    for base in ent.bases:

        inherited.extend(
            get_base_properties(
                base,
                baseclasses
            )
        )

    ent.properties = dedupe_properties(
        inherited + ent.properties
    )

with open("KPEntities.qrk", "w", encoding="utf8") as f:

    f.write("""QQRKSRC1
{
  QuArKProtected = "1"
  Description = "KingPin Entities"

  orig_tex:incl= {tex = "common/0_origin"}
  trig_tex:incl= {tex = "common/0_trigger"}
  t_originpoly:incl =
  {
    ORIGIN:p =
    {
      east:f   = {v= '64 0 0 64 128 0 64 0 128'   orig_tex=!}
      west:f   = {v='-64 0 0 -64 0 128 -64 128 0' orig_tex=! m="1"}
      north:f  = {v= '0 64 0 0 64 128 128 64 0'   orig_tex=! m="1"}
      south:f  = {v='0 -64 0 128 -64 0 0 -64 128' orig_tex=!}
      up:f     = {v= '0 0 64 128 0 64 0 128 64'   orig_tex=!}
      down:f   = {v='0 0 -64 0 128 -64 128 0 -64' orig_tex=! m="1"}
    }
    poly:p =
    {
      east:f = { v = '32 -32 -32 32 96 -32 32 -32 96' tex = "[auto]" }
      west:f = { v = '-32 -32 -32 -32 -32 96 -32 96 -32' tex = "[auto]" m = "1" }
      north:f = { v = '-32 32 -32 -32 32 96 96 32 -32' tex = "[auto]" m = "1" }
      south:f = { v = '-32 -32 -32 96 -32 -32 -32 -32 96' tex = "[auto]" }
      up:f = { v = '-32 -32 32 96 -32 32 -32 96 32' tex = "[auto]" }
      down:f = { v = '-32 -32 -32 -32 96 -32 96 -32 -32' tex = "[auto]" m = "1" }
    }
  }
  t_triggerpoly:incl =
  {
    poly:p =
    {
      east:f   = {v= '64 0 0 64 128 0 64 0 128'   trig_tex=!}
      west:f   = {v='-64 0 0 -64 0 128 -64 128 0' trig_tex=! m="1"}
      north:f  = {v= '0 64 0 0 64 128 128 64 0'   trig_tex=! m="1"}
      south:f  = {v='0 -64 0 128 -64 0 0 -64 128' trig_tex=!}
      up:f     = {v= '0 0 64 128 0 64 0 128 64'   trig_tex=!}
      down:f   = {v='0 0 -64 0 128 -64 128 0 -64' trig_tex=! m="1"}
    }
  }

  Toolbox Folders.qtx =
  {
    ToolBox = "New map items..."
    Root = "KingPin Entities.qtxfolder"

    KingPin Entities.qtxfolder =
    {
""")

    folders = {}

    for ent in entities:
        folder = get_folder(ent.name)

        if folder not in folders:
            folders[folder] = []

        folders[folder].append(ent)

    for folder_name in sorted(folders, key=str.lower):

        f.write(f'''
      {folder_name}.qtxfolder =
      {{
''')
   
        for ent in folders[folder_name]:
            f.write(emit_toolbox_entity(ent))

        f.write('''
      }
''')
    f.write("""
    }
  }

  Entity Forms.qctx =
  {
""")

    for ent in entities:
        f.write(textwrap.indent(emit_form(ent), "    "))
    f.write("""
  }
}
""")

print("entities:", len(entities))
print("baseclasses:", len(baseclasses))
print("entities:", len(entities))


