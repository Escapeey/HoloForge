"""Scripts that run INSIDE Blender's Python, plus the portable-Blender bootstrap.

The pipeline never imports these modules. ``pipeline/build.py`` launches Blender with
``--python pipeline/blender/<script>.py``, and the script imports the rest of the package back.
"""
