#! python 3
# Installer: Distance Measure (Rhino 8 / 9)
# In Rhino run the RunPythonScript command and pick this file.
# Copies the plugin, creates the “DistanceMeasure”, “CameraRuler” and “Ruler3D” commands and a toolbar with an icon.
import os
import shutil
import uuid
import Rhino
import scriptcontext as sc

NAZOV = "Distance Measure"
ALIAS = "DistanceMeasure"
ALIAS_PRAVITKO = "CameraRuler"
SPUSTAC = "camera_ruler.py"
ALIAS_PRAVITKO3D = "Ruler3D"
SPUSTAC3D = "ruler_3d.py"
TU = os.path.dirname(os.path.abspath(__file__))
CIEL = sc.sticky.pop("pm_install_test_dir", None) or os.path.join(
    os.path.expanduser("~"), "RhinoPlugins", "DistanceMeasure")
TEST = "Test" in CIEL

# fixed GUIDs so a reinstall just updates the same toolbar
G_FILE = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9f20"
G_GROUP = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9f21"
G_GROUP_ITEM = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9f22"
G_BAR = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9f23"
G_BAR_ITEM = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9f24"
G_MACRO = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9f25"
G_ICON = "6b1f3e2a-7c44-4d1e-9a51-0d7c2f3a9f26"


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
      <tooltip><locale_1033>Distance Measure (shortest / longest, points, axes, projection)</locale_1033></tooltip>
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
    zdroj = os.path.join(TU, "distance_measure.py")
    if not os.path.isfile(zdroj):
        Rhino.UI.Dialogs.ShowMessage("The file distance_measure.py is missing next to the installer.\n"
                                     "Unzip the whole ZIP and run the installer from the unzipped folder.", NAZOV)
        return
    os.makedirs(CIEL, exist_ok=True)
    skript = os.path.join(CIEL, "distance_measure.py")
    shutil.copyfile(zdroj, skript)
    for spust in (SPUSTAC, SPUSTAC3D):
        if os.path.isfile(os.path.join(TU, spust)):
            shutil.copyfile(os.path.join(TU, spust), os.path.join(CIEL, spust))
    svg = open(os.path.join(TU, "icon.svg"), encoding="utf-8").read().strip()
    shutil.copyfile(os.path.join(TU, "icon.svg"), os.path.join(CIEL, "icon.svg"))

    # command (alias)
    if not TEST:
        nastav_alias(ALIAS, '! _-RunPythonScript "%s"' % skript)
        nastav_alias(ALIAS_PRAVITKO, '! _-RunPythonScript "%s"' % os.path.join(CIEL, SPUSTAC))
        nastav_alias(ALIAS_PRAVITKO3D, '! _-RunPythonScript "%s"' % os.path.join(CIEL, SPUSTAC3D))

    # toolbar with icon
    cesta_rui = os.path.join(CIEL, "DistanceMeasure.rui")
    panel = "no"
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
                panel = "yes"
    except Exception as ex:
        panel = "error: %s" % ex

    sprava = ("Done – %s is installed.\n\n"
              "• To start: type the command  %s  (or click the icon in the “%s” toolbar).\n"
              "• Camera ruler: the command  %s,  3D ruler: the command  %s  (or the buttons in the window).\n"
              "• The plugin is in:\n  %s\n"
              "• Toolbar with icon loaded: %s\n\n"
              "The guide is in Guide.pdf." % (NAZOV, ALIAS, NAZOV, ALIAS_PRAVITKO, ALIAS_PRAVITKO3D, CIEL, panel))
    print(sprava)
    if not TEST:
        Rhino.UI.Dialogs.ShowMessage(sprava, NAZOV)
        Rhino.RhinoApp.RunScript('! _-RunPythonScript "%s"' % skript, False)


if __name__ == "__main__":
    main()
