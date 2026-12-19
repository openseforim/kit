"""Open Seforim build kit: the code that the openseforim.org readers share.

    from oskit import oslib, cite, toc          # in a reader's scripts/build_site.py
    py -3.13 -m oskit.postbuild <slug> <dir>    # the post-build pass over a work's built pages
    py -3.13 -m oskit.verses check data/part-01.en.txt
"""
__version__ = "0.17.0"
