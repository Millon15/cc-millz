#!/usr/bin/env python3
"""Run the pinned webrev CLI with Markdown figures enabled for full-size reviews."""

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent


def enable_graphics(webrev):
    try:
        if not (SCRIPTS / "graphics/webrev_graphics.py").is_file():
            raise ImportError("missing graphics/webrev_graphics.py")
        sys.path.insert(0, str(SCRIPTS / "graphics"))
        import webrev_graphics
    except Exception as error:
        reason = " ".join(str(error).splitlines())
        print(f"webrev: graphics off: {reason}", file=sys.stderr)
        return
    webrev.build_page = lambda data: webrev_graphics.build_page(webrev, data)


def main():
    plugin = SCRIPTS.parent / "skills/webrev/scripts/webrev.py"
    exported = SCRIPTS.parent.parent / "scripts/webrev.py"
    vendor = exported if SCRIPTS.parent.name == "_plugin" else plugin
    if not vendor.is_file():
        print(f"webrev: missing vendored script (plugin: {plugin}, export: {exported})", file=sys.stderr)
        return 1
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(vendor.parent))
    import webrev

    if sys.argv[1:2] == ["render"]:
        enable_graphics(webrev)
    elif sys.argv[1:2] == ["review"]:
        review = webrev.review

        def review_document(file, options):
            if not options.fit and not options.render:
                enable_graphics(webrev)
            return review(file, options)

        webrev.review = review_document
    return webrev.main()


if __name__ == "__main__":
    sys.exit(main())
