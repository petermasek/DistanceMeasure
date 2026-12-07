#! python 3
# Inštalátor: Meranie vzdialenosti (Rhino 8 / 9)
# Spusti v Rhine príkazom RunPythonScript a vyber tento súbor.
# Skopíruje plugin, vytvorí príkazy „Vzdialenost“, „Pravitko“ a „Pravitko3D“ a panel s ikonkou.
import os
import shutil
import uuid
import Rhino
import scriptcontext as sc

NAZOV = "Meranie vzdialenosti"
ALIAS = "Vzdialenost"
ALIAS_PRAVITKO = "Pravitko"
SPUSTAC = "pravitko.py"
ALIAS_PRAVITKO3D = "Pravitko3D"
SPUSTAC3D = "pravitko3d.py"
TU = os.path.dirname(os.path.abspath(__file__))
CIEL = sc.sticky.pop("pm_install_test_dir", None) or os.path.join(
    os.path.expanduser("~"), "RhinoPluginy", "MeranieVzdialenosti")
TEST = "Test" in CIEL

# pevné GUID, aby opakovaná inštalácia len aktualizovala ten istý panel
G_FILE = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9e10"
G_GROUP = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9e11"
G_GROUP_ITEM = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9e12"
G_BAR = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9e13"
G_BAR_ITEM = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9e14"
G_MACRO = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9e15"
G_ICON = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9e16"


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def rui(skript, svg):
    svg_dark = svg.replace('stroke="#000000"', 'stroke="#FFFFFF"')
    makro = '! _-RunPythonScript "%s"' % skript
    return '''<?xml version="1.0" encoding="utf-8"?>
<RhinoUI major_ver="5" minor_ver="0" guid="{G_FILE}" localize="False" default_language_id="1033" dpi_scale="100">
  <extend_rhino_menus />
  <menus />
  <tool_bar_groups>
    <tool_bar_group guid="{G_GROUP}" dock_bar_guid64="00000000-0000-0000-0000-000000000000" active_tool_bar_group="{G_BAR}" single_file="False" hide_single_tab="False">
      <text><locale_1033>{NAZOV}</locale_1033></text>
      <tool_bar_group_item guid="{G_GROUP_ITEM}" major_version="1" minor_version="1">
        <text><locale_1033>{NAZOV}</locale_1033></text>
        <tool_bar_id>{G_BAR}</tool_bar_id>
      </tool_bar_group_item>
      <dock_bar_info dpi_scale="100" dock_bar="False" docking="True" horz="False" visible="True" floating="True" mru_float_style="8192" bar_id="59500" mru_width="1" point_pos="-2,-2" float_point="300,200" rect_mru_dock_pos="0,0,0,0" dock_location="left" float_size="80,60" />
    </tool_bar_group>
  </tool_bar_groups>
  <tool_bars>
    <tool_bar guid="{G_BAR}" bitmap_id="{G_ICON}">
      <text><locale_1033>{NAZOV}</locale_1033></text>
      <tool_bar_item guid="{G_BAR_ITEM}">
        <text><locale_1033>{NAZOV}</locale_1033></text>
        <left_macro_id>{G_MACRO}</left_macro_id>
      </tool_bar_item>
    </tool_bar>
  </tool_bars>
  <macros>
    <macro_item guid="{G_MACRO}" bitmap_id="{G_ICON}">
      <button_text><locale_1033>{NAZOV}</locale_1033></button_text>
      <menu_text><locale_1033>{NAZOV}</locale_1033></menu_text>
      <tooltip><locale_1033>Meranie vzdialenosti (najkratšia / najdlhšia, body, osi, projekcia)</locale_1033></tooltip>
      <script>{MAKRO}</script>
    </macro_item>
  </macros>
  <icons>
    <icon guid="{G_ICON}">
      <light>
{SVG}
      </light>
      <dark>
{SVG_DARK}
      </dark>
    </icon>
  </icons>
  <bitmaps />
  <scripts />
</RhinoUI>
'''.format(G_FILE=G_FILE, G_GROUP=G_GROUP, G_GROUP_ITEM=G_GROUP_ITEM, G_BAR=G_BAR, G_BAR_ITEM=G_BAR_ITEM,
           G_MACRO=G_MACRO, G_ICON=G_ICON, NAZOV=NAZOV, MAKRO=esc(makro), SVG=svg, SVG_DARK=svg_dark)


def nastav_alias(meno, makro):
    # SetMacro mení len existujúci alias – nový treba pridať cez Add
    al = Rhino.ApplicationSettings.CommandAliasList
    if al.IsAlias(meno):
        al.SetMacro(meno, makro)
    else:
        al.Add(meno, makro)


def main():
    zdroj = os.path.join(TU, "meranie_vzdialenosti.py")
    if not os.path.isfile(zdroj):
        Rhino.UI.Dialogs.ShowMessage("Chýba súbor meranie_vzdialenosti.py vedľa inštalátora.\n"
                                     "Rozbaľ celý ZIP a spusti inštalátor z rozbaleného priečinka.", NAZOV)
        return
    os.makedirs(CIEL, exist_ok=True)
    skript = os.path.join(CIEL, "meranie_vzdialenosti.py")
    shutil.copyfile(zdroj, skript)
    for spust in (SPUSTAC, SPUSTAC3D):
        if os.path.isfile(os.path.join(TU, spust)):
            shutil.copyfile(os.path.join(TU, spust), os.path.join(CIEL, spust))
    svg = open(os.path.join(TU, "ikona.svg"), encoding="utf-8").read().strip()
    shutil.copyfile(os.path.join(TU, "ikona.svg"), os.path.join(CIEL, "ikona.svg"))

    # príkaz (alias)
    if not TEST:
        nastav_alias(ALIAS, '! _-RunPythonScript "%s"' % skript)
        nastav_alias(ALIAS_PRAVITKO, '! _-RunPythonScript "%s"' % os.path.join(CIEL, SPUSTAC))
        nastav_alias(ALIAS_PRAVITKO3D, '! _-RunPythonScript "%s"' % os.path.join(CIEL, SPUSTAC3D))

    # panel s ikonkou
    cesta_rui = os.path.join(CIEL, "MeranieVzdialenosti.rui")
    panel = "nie"
    try:
        tf = Rhino.RhinoApp.ToolbarFiles.FindByPath(cesta_rui)
        if tf is not None:
            tf.Close(False)
        with open(cesta_rui, "w", encoding="utf-8") as fh:
            fh.write(rui(skript, svg))
        if not TEST:
            tf = Rhino.RhinoApp.ToolbarFiles.Open(cesta_rui)
            if tf is not None:
                for i in range(tf.GroupCount):
                    tf.GetGroup(i).Visible = True
                panel = "áno"
    except Exception as ex:
        panel = "chyba: %s" % ex

    sprava = ("Hotovo – %s je nainštalované.\n\n"
              "• Spustenie: napíš príkaz  %s  (alebo klikni na ikonku v paneli „%s“).\n"
              "• Pravítko na kameru: príkaz  %s,  pravítko 3D: príkaz  %s  (alebo tlačidlá v okne).\n"
              "• Plugin je v priečinku:\n  %s\n"
              "• Panel s ikonkou načítaný: %s\n\n"
              "Návod je v súbore Navod.pdf." % (NAZOV, ALIAS, NAZOV, ALIAS_PRAVITKO, ALIAS_PRAVITKO3D, CIEL, panel))
    print(sprava)
    if not TEST:
        Rhino.UI.Dialogs.ShowMessage(sprava, NAZOV)
        Rhino.RhinoApp.RunScript('! _-RunPythonScript "%s"' % skript, False)


if __name__ == "__main__":
    main()
