"""The jeep course as the game builds it (AJeepCourse), on flat ground at its real place, so that the landscape shader reads the right maps."""
import os

import unreal

import stage

stage.new("course", ground=None)
N0, E0, H0 = 600.0, -1640.0, 25.0          # JeepCourseShape.h; without a landscape the course takes 25 m
g = stage.put("/Engine/BasicShapes/Plane", (N0, E0, H0), scale=(700, 700, 1), material=unreal.load_asset("/Game/Flight/Materials/M_Island"))
unreal.SystemLibrary.execute_console_command(None, "ssf.CourseKit " + os.environ.get("SSF_KIT", "Course"))
c = stage.EAS.spawn_actor_from_class(unreal.JeepCourse, unreal.Vector(0, 0, 0))
c.build()


def at(name, u, v, h, tu, tv, th, fov=65, hour=11.0):
    """camera at (u east, v south, h above the ground) looking at (tu, tv, th)"""
    stage.cam(name, (N0 - v, E0 + u, H0 + h), look=(N0 - tv, E0 + tu, H0 + th), fov=fov, hour=hour)


at("drive", -78, -50, 1.7, -50, -50, 0.3, 72)
at("close", -40, -52, 1.3, -37, -50, 0, 60)
at("verge", -38, -58.5, 1.4, -31, -55.5, 0, 65)
at("hill", -62, -30, 2.2, -38, 0, 3.5, 60)
at("foot", -70, -22, 1.6, -52, -8, 1.2, 60)
at("jump", 5, -40, 2.0, 24, -50, 1.0, 65)
at("tyres", 6, -44.5, 1.2, 10.5, -43, 0.4, 45)
at("bank", 66, -38, 2.0, 122, -20, 2.5, 65)
at("rocks", 36, -14, 2.2, 60, 0, 0, 65)
at("above", -120, 75, 42, 0, 0, 0, 65)
at("ruts", -30, -50.4, 0.75, -22, -50.0, 0.0, 60)
at("start", -86, -46, 1.8, -52, -53, 1.6, 75)
at("lip", 12.5, -47.5, 1.6, 21, -51, 1.7, 65)
at("side", 17, -37.5, 1.5, 18, -44, 0.8, 65)
at("post", 46, -53, 1.9, 34, -65.4, 1.9, 60)
at("curve", 100, -44, 1.8, 134, -20, 2.5, 70)
at("overview", -150, -150, 60, 10, 5, 0, 60)
at("evening", -78, -47, 1.7, -40, -50, 0.3, 72, 17.6)
