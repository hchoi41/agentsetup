"""The local review interface and its immutable fictional examples."""
from importlib.resources import files

from .brief import brief
from .case_prep import intake, summary
from .compute import digest
from . import receipt
from .casebook import PINS, PRIOR_PINS
from .docket import outline
from .evidence import case_reader, local_path, packaged
from .io import EXIT, dump, parse, require
from .review_case import review


def register(commands):
    p = commands.add_parser("review", help="Check a complete case and its procedures. Try review @late")
    p.add_argument("case", help="Local case JSON or " + ", ".join(sorted(PINS)))
    p.add_argument("--pin", help="Reviewed case SHA-256 obtained independently of the submitted files")
    p.add_argument("--prior-pin", help="First design SHA-256 held separately before checklist disclosure")
    p.add_argument("--intake", action="store_true", help="Show the review questions without opening evidence")
    p.add_argument("--plan", action="store_true", help="Record a delegate plan before seeing another list")
    p.add_argument("--json", action="store_true", help="Print the full machine-readable result")
    p.add_argument("--out", help="Create a new evidence report directory")
    p.add_argument("--sensitivity", action="store_true", help="Test loss of access to each available source in memory")
    p.add_argument("--pair-loss", action="store_true", help="Test single and simultaneous loss of two records")
    p.add_argument("--xlsx", action="store_true", help="Add an Excel inspection copy under --out")
    audit = commands.add_parser("check-export", help="Identify any altered report file without executing it")
    audit.add_argument("folder", help="A previously exported review folder")
    audit.add_argument("--pin", help="Original export receipt SHA-256, kept separately")


def evaluate_case(name, pin=None, plan_only=False, intake_only=False, prior_pin=None, sensitivity=False, pair_loss=False):
    require(not ((sensitivity or pair_loss) and (intake_only or plan_only)), "Run sensitivity only on a complete review")
    example = name.startswith("@")
    if example:
        require(name in PINS and pin is None and prior_pin is None, "Use a known sample on its own or a real case path with --pin")
        prior_pin = PRIOR_PINS.get(name)
        raw, read, pin = packaged(name[1:] + ".json"), packaged, PINS[name]
    else:
        raw, read = case_reader(name)
    if intake_only:
        return intake(raw)
    if plan_only:
        return outline(parse(raw.decode("utf-8-sig")))
    out = review(raw, pin, read, prior_pin, sensitivity=sensitivity, pair_loss=pair_loss)
    if example:
        out["illustration"] = "Fictional example " + name + " · no operational approval"
    return out


def write_case(out, directory, workbook=False):
    from .trace_tables import tables
    target = local_path(directory)
    require(target.parent.is_dir() and not target.exists(), "Choose a new folder under an existing directory")
    require("checks" in out and "verdict" in out, "Use a reviewed case to export the inspection files")
    record = (dump(out, pretty=True) + "\n").encode("utf8")
    extras = tables(out)
    extras["decision.json"] = record
    extras["review.txt"] = brief(out).encode("utf8")
    extras["recheck.R"] = files("fpr").joinpath("recheck.R").read_bytes()
    if workbook:
        from .inspection import build
        extras["review.xlsx"] = build(out, record)
    extras[receipt.RECEIPT] = receipt.manifest(extras)
    # Write the receipt last. A partial export cannot pass the receipt check.
    target.mkdir(exist_ok=False)
    for name, raw in extras.items():
        with (target / name).open("xb") as stream:
            stream.write(raw)
    return digest(extras[receipt.RECEIPT])


def run(args):
    require(not args.xlsx or args.out, "Use --out with --xlsx")
    require(not (args.plan and args.intake), "Choose either --plan or --intake")
    require(not (args.plan or args.intake) or (args.out is None and args.pin is None and args.prior_pin is None),
            "Use --plan or --intake alone before running checks")
    require(args.out is None or args.out.strip(), "Use a new output directory name")
    out = evaluate_case(args.case, args.pin, args.plan, args.intake, args.prior_pin, args.sensitivity, args.pair_loss)
    if args.intake:
        print(dump(out, pretty=True) if args.json else summary(out))
        return 0
    if args.out is not None:
        if "checks" in out:
            out["export_receipt_sha256"] = write_case(out, args.out, args.xlsx)
        else:
            out["export"] = "No report folder created without a matching approved case"
    print(dump(out, pretty=True) if args.json else brief(out).rstrip())
    if not args.json and "export_receipt_sha256" in out:
        print("Keep the export receipt SHA-256 separately   " + out["export_receipt_sha256"])
    if not args.json and "export" in out:
        print(out["export"])
    return EXIT[out["verdict"]] if "verdict" in out else 0
