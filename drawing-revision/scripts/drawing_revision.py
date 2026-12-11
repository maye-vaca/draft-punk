import sys

from archkit.pdf_revision import main


if __name__ == "__main__":
    if sys.argv[1:2] == ["workspace"]:
        from archkit.workbench import main as workspace_main
        workspace_main(sys.argv[2:])
    elif sys.argv[1:2] == ["svg"]:
        from archkit.svg_revision import main as svg_main
        svg_main(sys.argv[2:])
    else:
        main()
