"""Prepare two synthetic architect smoke cases, not acceptance results."""

import argparse
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_phase_c import coordinated_brief, coordinated_proposal, contract
from test_pdf_revision import drawing, make_pdf
from pypdf import PdfReader, PdfWriter


def prepare(output):
    output = Path(output).absolute()
    resolved = output.resolve()
    if resolved == ROOT or resolved.is_relative_to(ROOT):
        raise ValueError("Use a new pilot directory outside the source checkout")
    if output.exists():
        raise FileExistsError("Pilot directory already exists; nothing overwritten")
    output.mkdir(parents=True)
    source = output / "source.pdf"
    make_pdf(source)
    project = output / "supported"
    drawing.initialize(source, project, coordinated_brief(), contract())
    drawing.write_json(output / "proposal-01.json", coordinated_proposal(project))
    drawing.write_json(output / "proposal-02.json",
                       coordinated_proposal(project, "markup-02", "markup-01", 50.8))
    writer = PdfWriter()
    writer.append(PdfReader(source))
    writer.encrypt("synthetic-smoke-password-not-an-authorization")
    with (output / "blocked-encrypted.pdf").open("xb") as stream:
        writer.write(stream)
    for name in ("architect-smoke-pilot.md", "architect-smoke-results.md"):
        content = (ROOT / "drawing-revision" / "references" / name).read_bytes()
        (output / name).write_bytes(content)
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True,
                        help="New authorized directory outside the checkout")
    args = parser.parse_args(argv)
    try:
        output = prepare(args.output)
    except (OSError, ValueError) as error:
        print(f"Pilot preparation failed; inspect any partial new files: {error}", file=sys.stderr)
        return 1
    print(f"Prepared synthetic inputs only: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
