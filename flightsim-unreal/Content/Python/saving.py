"""Saving assets while other editors and games run: for every import script, so that none of them waits on its own.

ssf.py starts all editors and games so that a file they have open can be replaced (SHARE there). A save therefore only fails
when some other program holds the file. Then a job tries again for WAIT seconds in all, not per asset, because it keeps a
place in the queue meanwhile. What is still missing after that is returned, and the studio reports the job as failed.
"""
import time

import unreal

WAIT = 30.0
_until = None       # studio_server.py loads this module anew for every job


def release():
    """lets go of the files this editor has open"""
    try:
        unreal.IslandBuilderLibrary.release_asset_files()
    except AttributeError:
        pass


def save(*assets):
    """saves them even if they count as unchanged; returns those that could not be saved"""
    global _until
    held = [a for a in assets if a and not unreal.EditorAssetLibrary.save_loaded_asset(a, False)]
    while held:
        _until = _until or time.time() + WAIT
        if time.time() > _until:
            break
        release()
        time.sleep(3)
        held = [a for a in held if not unreal.EditorAssetLibrary.save_loaded_asset(a, False)]
    return held
