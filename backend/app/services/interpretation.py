
import re
from typing import Any


CLINICAL_GUIDANCE = {
    "hemoglobin": {
        "what_it_measures": "Hemoglobin is the protein in red blood cells that carries oxygen throughout the body.",
        "LOW": (
            "A low hemoglobin level may be associated with anemia, "
            "iron or vitamin deficiency, blood loss, or certain chronic conditions."
        ),
        "HIGH": (
            "A high hemoglobin level may be associated with dehydration, "
            "smoking, or conditions that affect oxygen levels."
        ),
    },
    "wbc": {
        "what_it_measures": "White blood cell count measures cells that help the body fight infections and respond to inflammation.",
        "LOW": (
            "A low WBC count may be associated with certain infections, "
            "medications, or reduced blood cell production."
        ),
        "HIGH": (
            "A high WBC count may be associated with infection, inflammation, "
            "physical stress, or certain medications."
        ),
    },
    "platelet": {
        "what_it_measures": "Platelets are blood components that help form clots and control bleeding.",
        "LOW": (
            "A low platelet count may be associated with infections, "
            "some medications, immune conditions, or liver-related problems."
        ),
        "HIGH": (
            "A high platelet count may be associated with inflammation, "
            "iron deficiency, infection, or other conditions."
        ),
    },
    "rbc": {
        "what_it_measures": "Red blood cell count measures the number of red blood cells that carry oxygen.",
        "LOW": (
            "A low RBC count may be associated with anemia, nutritional deficiencies, "
            "blood loss, or certain chronic conditions."
        ),
        "HIGH": (
            "A high RBC count may be associated with dehydration, smoking, "
            "or conditions that affect oxygen supply."
        ),
    },
    "hematocrit": {
        "what_it_measures": "Hematocrit measures the percentage of blood volume made up of red blood cells.",
        "LOW": (
            "A low hematocrit may be associated with anemia, blood loss, "
            "nutritional deficiencies, or overhydration."
        ),
        "HIGH": (
            "A high hematocrit may be associated with dehydration, "
            "smoking, or increased red blood cell production."
        ),
    },
}


def get_test_key(test_name: Any) -> str:
    name = re.sub(
        r"[^a-z]",
        "",
        str(test_name or "").lower()
    )

    aliases = {
        "hb": "hemoglobin",
        "haemoglobin": "hemoglobin",
        "hemoglobin": "hemoglobin",
        "wbc": "wbc",
        "whitebloodcell": "wbc",
        "whitebloodcellcount": "wbc",
        "totalleukocytecount": "wbc",
        "tlc": "wbc",
        "platelet": "platelet",
        "platelets": "platelet",
        "plateletcount": "platelet",
        "plt": "platelet",
        "rbc": "rbc",
        "redbloodcell": "rbc",
        "redbloodcellcount": "rbc",
        "hematocrit": "hematocrit",
        "hct": "hematocrit",
        "pcv": "hematocrit",
        "packedcellvolume": "hematocrit",
    }

    return aliases.get(name, name)


def interpret_lab_result(result: dict[str, Any]) -> dict[str, Any]:
    test_name = result.get("test_name")
    value = result.get("result_value")
    unit = result.get("unit")
    reference_range = result.get("reference_range")

    output = {
        "test_name": test_name,
        "result_value": value,
        "unit": unit,
        "reference_range": reference_range,
        "interpretation": "NOT_AVAILABLE",
        "explanation": "Reference range could not be interpreted.",
        "clinical_explanation": {
            "what_it_measures": "Information is not available for this test.",
            "possible_reasons": (
                "A clinical explanation cannot be generated without "
                "a supported test name and valid reference range."
            ),
            "suggested_next_step": (
                "Check the laboratory report and consult a qualified "
                "healthcare professional if you have concerns."
            ),
        },
    }

    if value is None or reference_range is None:
        return output

    pattern = (
        r"^\s*"
        r"(?P<low>-?\d+(?:\.\d+)?)"
        r"\s*[-–—]\s*"
        r"(?P<high>-?\d+(?:\.\d+)?)"
        r"\s*$"
    )

    match = re.match(pattern, str(reference_range))

    if not match:
        return output

    try:
        low = float(match.group("low"))
        high = float(match.group("high"))
        numeric_value = float(value)
    except (TypeError, ValueError):
        return output

    if low > high:
        return output

    if numeric_value < low:
        status = "LOW"
        explanation = (
            f"{test_name} is below the supplied laboratory reference range."
        )
    elif numeric_value > high:
        status = "HIGH"
        explanation = (
            f"{test_name} is above the supplied laboratory reference range."
        )
    else:
        status = "NORMAL"
        explanation = (
            f"{test_name} is within the supplied laboratory reference range."
        )

    test_key = get_test_key(test_name)
    guidance = CLINICAL_GUIDANCE.get(test_key)

    if guidance:
        possible_reasons = guidance.get(
            status,
            "No additional abnormal-result explanation is available."
        )

        what_it_measures = guidance["what_it_measures"]
    else:
        what_it_measures = (
            "This laboratory parameter is measured as part of the blood test."
        )
        possible_reasons = (
            "Specific clinical information is not available for this parameter."
        )

    if status == "NORMAL":
        next_step = (
            "This value is within the supplied reference range. "
            "Continue routine follow-up as advised by your healthcare professional."
        )
    elif status in ("LOW", "HIGH"):
        next_step = (
            "Discuss this result with a qualified healthcare professional. "
            "Interpretation depends on symptoms, medical history, and other test results."
        )
    else:
        next_step = (
            "Review the laboratory report with a qualified healthcare professional."
        )

    output["interpretation"] = status
    output["explanation"] = explanation
    output["clinical_explanation"] = {
        "what_it_measures": what_it_measures,
        "possible_reasons": possible_reasons,
        "suggested_next_step": next_step,
    }

    return output


def interpret_multiple_results(
    results: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    return [
        interpret_lab_result(result)
        for result in results
    ]
