from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load_verifier():
    path = Path("09_Validation/tools/verify_ka90005_capture.py")
    spec = spec_from_file_location("verify_ka90005_capture", path)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_amount_residual_is_reported_not_repaired() -> None:
    verifier = _load_verifier()
    row = {
        "dfrt_trde_sel": "399596",
        "dfrt_trde_buy": "479642",
        "dfrt_trde_netprps": "+80046",
        "ndiffpro_trde_sel": "6986025",
        "ndiffpro_trde_buy": "6234531",
        "ndiffpro_trde_netprps": "--751493",
        "all_sel": "7385621",
        "all_buy": "6714173",
        "all_netprps": "--671448",
        "dfrt_trde_sell_qty": "2016",
        "dfrt_trde_buy_qty": "2472",
        "dfrt_trde_netprps_qty": "+456",
        "ndiffpro_trde_sell_qty": "71462",
        "ndiffpro_trde_buy_qty": "57397",
        "ndiffpro_trde_netprps_qty": "--14065",
    }

    diagnostics, observed = verifier._analyze_net_arithmetic([row])

    assert diagnostics["quantity"]["status"] == "EXACT_PASS"
    assert diagnostics["quantity"]["mismatch_count"] == 0
    assert diagnostics["amount"]["mismatch_count"] == 1
    assert diagnostics["amount"]["max_abs_residual"] == 1
    assert diagnostics["amount"]["nonzero_residual_histogram"] == {"1": 1}
    assert diagnostics["amount"]["status"] == "SOURCE_RESIDUAL_OBSERVED_REVIEW_REQUIRED"
    assert "ndiffpro_trde_netprps" in observed
    assert "ndiffpro_trde_netprps_qty" in observed



def test_quantity_residual_is_reported_not_repaired() -> None:
    verifier = _load_verifier()
    row = {
        "dfrt_trde_sel": "399596",
        "dfrt_trde_buy": "479642",
        "dfrt_trde_netprps": "+80046",
        "ndiffpro_trde_sel": "6985273",
        "ndiffpro_trde_buy": "6234193",
        "ndiffpro_trde_netprps": "--751080",
        "all_sel": "7384869",
        "all_buy": "6713835",
        "all_netprps": "--671034",
        "dfrt_trde_sell_qty": "2016",
        "dfrt_trde_buy_qty": "2472",
        "dfrt_trde_netprps_qty": "+456",
        "ndiffpro_trde_sell_qty": "71452",
        "ndiffpro_trde_buy_qty": "57394",
        "ndiffpro_trde_netprps_qty": "--14059",
    }

    diagnostics, observed = verifier._analyze_net_arithmetic([row])

    assert diagnostics["quantity"]["mismatch_count"] == 1
    assert diagnostics["quantity"]["max_abs_residual"] == 1
    assert diagnostics["quantity"]["nonzero_residual_histogram"] == {"-1": 1}
    assert diagnostics["quantity"]["status"] == "SOURCE_RESIDUAL_OBSERVED_REVIEW_REQUIRED"
    assert "ndiffpro_trde_netprps_qty" in observed
