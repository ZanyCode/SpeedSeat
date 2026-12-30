"""Faces of the garrison in hard sun, under a cap and bare: where do the dots at the edges of shadows come from?  SSF_VARS="r.a=0;r.b=1" tries settings.

Uses what is in the project and imports nothing."""
import os

import unreal

import import_fort_people as F
import stage

stage.new("fort_people_shadow", ground="dirt")
J = F.info()
for i, (n, look) in enumerate((("soldier_b", 0), ("soldier_d", 1), ("soldier_c", 2), ("sport", 0), ("soldier_a", 0))):
    F.group(unreal.load_asset(f"{F.HOME}/SM_{n}"), [((0, i * .7, 0), 10, 1, [*F.data("stand", J["figures"][n]["looks"][look], 0, J=J)[:12], 0.0, *F.data("stand", J["figures"][n]["looks"][look], 0, J=J)[13:]])])
w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
for v in os.environ.get("SSF_VARS", "").split(";"):
    if v:
        unreal.SystemLibrary.execute_console_command(w, v.replace("=", " "))
        unreal.log("VAR " + v)
stage.cam("two", (1.1, .35, 1.62), look=(0, .35, 1.6), fov=50)
stage.cam("three", (1.3, 2.1, 1.62), look=(0, 2.1, 1.6), fov=60)
