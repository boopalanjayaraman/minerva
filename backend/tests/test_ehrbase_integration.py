"""
Integration tests for EHRbase sandbox.

Tests the full EHR write path:
  1. Template is present on the sandbox
  2. Create a new EHR record
  3. Post a composition using the minerva_encounter template
  4. Fetch the composition back and verify its content

Run from the backend/ directory:
  pytest tests/test_ehrbase_integration.py -v
"""

import os
import pytest
import httpx
from datetime import datetime, timezone

EHRBASE_URL = "https://sandkiste.ehrbase.org/ehrbase/rest/openehr/v1"
TEMPLATE_ID = "minerva_encounter"

_USER = os.getenv("EHRBASE_USERNAME")
_PASS = os.getenv("EHRBASE_PASSWORD")
_AUTH = (_USER, _PASS) if _USER else None

# ── Shared test fixtures ────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    with httpx.Client(timeout=15, auth=_AUTH) as c:
        yield c


@pytest.fixture(scope="module")
def ehr_id(client):
    """Create one EHR for the whole test module and return its ID."""
    r = client.post(
        f"{EHRBASE_URL}/ehr",
        headers={"Prefer": "return=representation"},
    )
    assert r.status_code == 201, f"EHR creation failed: {r.status_code} {r.text}"
    data = r.json()
    eid = data.get("ehr_id", {}).get("value") or data.get("ehr_id")
    assert eid, f"No ehr_id in response: {data}"
    print(f"\n  >>> ehr_id: {eid}")
    return eid


# ── Tests ───────────────────────────────────────────────────────────────────

class TestTemplate:
    def test_template_exists_on_sandbox(self, client):
        """Template must be uploaded before compositions can be posted."""
        r = client.get(f"{EHRBASE_URL}/definition/template/adl1.4")
        assert r.status_code == 200
        ids = [t.get("template_id") for t in r.json()]
        assert TEMPLATE_ID in ids, (
            f"Template '{TEMPLATE_ID}' not found on sandbox. "
            f"Run: bash scripts/upload_template.sh"
        )


class TestEhrCreation:
    def test_ehr_created_with_id(self, ehr_id):
        """EHR fixture should produce a valid UUID."""
        assert ehr_id
        assert len(ehr_id) == 36, f"ehr_id doesn't look like a UUID: {ehr_id}"

    def test_ehr_is_fetchable(self, client, ehr_id):
        """Created EHR should be retrievable by ID."""
        r = client.get(f"{EHRBASE_URL}/ehr/{ehr_id}")
        assert r.status_code == 200
        data = r.json()
        fetched_id = data.get("ehr_id", {}).get("value") or data.get("ehr_id")
        assert fetched_id == ehr_id


class TestCompositionWrite:
    NOW = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    STORY = (
        "Patient presents with persistent dry cough for 5 days. "
        "Mild fever 38.1°C. No shortness of breath. "
        "No known drug allergies. Lives alone."
    )
    SYNOPSIS = (
        "S: Dry cough ×5 days, low-grade fever 38.1°C, no dyspnoea.\n"
        "O: Temp 38.1°C, HR 82 bpm, SpO2 98%.\n"
        "A: Likely viral upper respiratory tract infection.\n"
        "P: Rest, hydration, paracetamol PRN. Review in 48h if no improvement."
    )

    @pytest.fixture(scope="class")
    def composition_uid(self, client, ehr_id):
        """Post one composition and return its UID for subsequent tests."""
        payload = {
            "ctx/language": "en",
            "ctx/territory": "US",
            "ctx/composer_name": "test.clinician@minerva.local",
            "ctx/time": self.NOW,
            "minerva_encounter/story_history:0/story": self.STORY,
            "minerva_encounter/story_history:0/time": self.NOW,
            "minerva_encounter/story_history:0/language|code": "en",
            "minerva_encounter/story_history:0/language|terminology": "ISO_639-1",
            "minerva_encounter/story_history:0/encoding|code": "UTF-8",
            "minerva_encounter/story_history:0/encoding|terminology": "IANA_character-sets",
            "minerva_encounter/clinical_synopsis:0/synopsis": self.SYNOPSIS,
            "minerva_encounter/clinical_synopsis:0/language|code": "en",
            "minerva_encounter/clinical_synopsis:0/language|terminology": "ISO_639-1",
            "minerva_encounter/clinical_synopsis:0/encoding|code": "UTF-8",
            "minerva_encounter/clinical_synopsis:0/encoding|terminology": "IANA_character-sets",
        }

        r = client.post(
            f"{EHRBASE_URL}/ehr/{ehr_id}/composition",
            params={"templateId": TEMPLATE_ID, "format": "FLAT"},
            headers={
                "Content-Type": "application/openehr.wt.flat.schema+json",
                "Accept": "application/json",
                "Prefer": "return=representation",
            },
            json=payload,
        )
        assert r.status_code in (200, 201), (
            f"Composition POST failed: {r.status_code}\n{r.text}"
        )
        data = r.json()
        uid = (
            data.get("uid", {}).get("value")
            or data.get("composition_uid")
            or data.get("uid")
            or data.get("minerva_encounter/_uid")
        )
        assert uid, f"No UID in composition response: {data}"
        print(f"\n  >>> composition_uid: {uid}")
        return uid

    def test_composition_posted(self, composition_uid):
        """Composition creation should return a non-empty UID."""
        assert composition_uid

    def test_composition_fetchable(self, client, ehr_id, composition_uid):
        """Posted composition should be retrievable by UID."""
        r = client.get(f"{EHRBASE_URL}/ehr/{ehr_id}/composition/{composition_uid}")
        assert r.status_code == 200

    def test_composition_contains_story(self, client, ehr_id, composition_uid):
        """Fetched composition body should include the story text."""
        r = client.get(
            f"{EHRBASE_URL}/ehr/{ehr_id}/composition/{composition_uid}",
            headers={"Accept": "application/json"},
        )
        assert r.status_code == 200
        body = r.text
        assert "cough" in body.lower(), "Story text not found in fetched composition"

    def test_composition_contains_synopsis(self, client, ehr_id, composition_uid):
        """Fetched composition body should include the SOAP synopsis text."""
        r = client.get(
            f"{EHRBASE_URL}/ehr/{ehr_id}/composition/{composition_uid}",
            headers={"Accept": "application/json"},
        )
        assert r.status_code == 200
        body = r.text
        assert "respiratory" in body.lower(), "Synopsis text not found in fetched composition"
