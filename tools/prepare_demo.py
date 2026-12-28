"""Reconstruct the full Exemplar-001 story once after cloning the repository."""
from hashlib import sha256
from pathlib import Path

DEMO = Path(__file__).resolve().parents[1] / "demo"
EXPECTED = "7939e14b425854a3348ef545a687438c1e79957f89144791f6736a924dfd5e7a"


def main():
    target = DEMO / "Exemplar-001.html"
    if target.exists():
        if sha256(target.read_bytes()).hexdigest() != EXPECTED:
            raise SystemExit(f"{target} differs from the bundled story. It was left unchanged.")
        print("Verified existing full-resolution Exemplar-001 story.")
        return
    try:
        story = b"".join((DEMO / "parts" / f"{target.name}.part{i:02d}").read_bytes()
                         for i in range(8))
    except FileNotFoundError as exc:
        raise SystemExit(f"Missing {exc.filename}. Check that all eight parts are present.") from exc
    if sha256(story).hexdigest() != EXPECTED:
        raise SystemExit("Story verification failed. Check the eight parts in demo/parts.")
    with target.open("xb") as out:
        out.write(story)
    print(f"Verified and wrote {target} ({len(story):,} bytes).")


if __name__ == "__main__":
    main()
