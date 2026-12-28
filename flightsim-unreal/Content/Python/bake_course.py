"""Works out the ground, stones and props of the jeep's course and saves them for the game, which then only loads them.

    python Tools/dev/ssf.py py Content/Python/bake_course.py

Needed after every change of JeepCourse*.h/.cpp, of its meshes and materials' names (import_course.py) or of the landscape under the course
(the game logs a warning when the landscape no longer fits). Reads the island's map, never saves it.
Result: Content/Flight/Jeep/Ground/DA_CourseDrive.uasset and DA_CourseLook.uasset (Git LFS), commit them with the change.
"""
import os
import time

import unreal

DEST = os.environ.get("SSF_DEST", "/Game/Flight/Jeep/Ground")
if not os.path.exists(os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "out", "course", "mound.f32")):
    raise RuntimeError("[course] run Tools/make_course_textures.py mound first")
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Island")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
t0 = time.time()
course = actors.spawn_actor_from_class(unreal.JeepCourse, unreal.Vector(0, 0, 0))
ok = course.bake(DEST)
actors.destroy_actor(course)
files = [os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), DEST[6:], n + ".uasset") for n in ("DA_CourseDrive", "DA_CourseLook")]
new = [f for f in files if os.path.exists(f) and os.path.getmtime(f) >= t0 - 1]
if not ok or len(new) < 2:
    raise RuntimeError("[course] not baked, see the log above")
unreal.log(f"[course] DONE baked in {time.time() - t0:.0f} s: " + ", ".join(f"{os.path.basename(f)} {os.path.getsize(f) / 1048576:.1f} MB" for f in new))
# the island was only read: leave it, so that nobody saves it by accident
unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
