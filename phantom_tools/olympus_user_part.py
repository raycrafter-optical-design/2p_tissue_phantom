"""The Olympus 20x/0.94W objective as a .zmx file and a RayCrafter user part (issue #21).

The pipeline is the generic one in ``patent_objective_user_part``; this module is the Olympus
20x's view of it (``objectives/olympus_xlumplfln20xw/``), with the same names as before the Nikon
16x and Olympus 40x (issue #53) were added. ``python -m phantom_tools.olympus_user_part --write``
rewrites the ``.zmx`` files and the user part.
"""

from functools import partial

from phantom_tools import patent_objective_user_part as _user_part
from phantom_tools.olympus_patent import OBJECTIVE
from phantom_tools.patent_objective_user_part import import_zmx

OBJECTIVE_DIR = OBJECTIVE.directory
CATALOGUE_ZMX = _user_part.zmx_path(OBJECTIVE, "catalogue")
MODEL_GLASS_ZMX = _user_part.zmx_path(OBJECTIVE, "model_glass")
GAUSS_STOP_ZMX = _user_part.zmx_path(OBJECTIVE, "gauss_stop")
USER_PART_FOLDER = _user_part.user_part_folder(OBJECTIVE)
USER_PART_NAME = _user_part.user_part_name(OBJECTIVE)

field_heights_mm = partial(_user_part.field_heights_mm, OBJECTIVE)
write_zmx_files = partial(_user_part.write_zmx_files, OBJECTIVE)
label_elements = partial(_user_part.label_elements, OBJECTIVE)
objective_state = partial(_user_part.objective_state, OBJECTIVE)
make_user_part = partial(_user_part.make_user_part, OBJECTIVE)
write_user_part = partial(_user_part.write_user_part, OBJECTIVE)

__all__ = ["import_zmx"]

if __name__ == "__main__":
    import sys

    if "--write" in sys.argv:
        for name, import_notes in write_zmx_files().items():
            print(name)
            for note in import_notes:
                print("  -", note)
        print(write_user_part())
    else:
        print(__doc__)
