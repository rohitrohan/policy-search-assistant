def test_masks_ssn_and_dob(detector):
    query = "What is the coverage for member SSN 123-45-6789 born on 3/15/1952?"
    masked, entities = detector.scan_and_mask(query)

    assert "[SSN_REDACTED]" in masked
    assert "[DOB_REDACTED]" in masked
    assert "123-45-6789" not in masked
    assert "3/15/1952" not in masked
    assert len(entities) >= 2


def test_masks_name_address_phone_mbi(detector):
    output = (
        "The member Dr. Smith at 123 Oak Street should call 555-123-4567 "
        "for prior authorization. Their MBI is A1234-567-89."
    )
    masked, entities = detector.scan_and_mask(output)

    assert "[NAME_REDACTED]" in masked
    assert "[ADDRESS_REDACTED]" in masked
    assert "[PHONE_REDACTED]" in masked
    assert "[MEMBER_ID_REDACTED]" in masked
    assert "Dr. Smith" not in masked
    assert len(entities) >= 3


def test_clean_text_passes_through(detector):
    clean = "Physical therapy is covered for 30 visits per year with a $40 copay."
    masked, entities = detector.scan_and_mask(clean)
    assert masked == clean
    assert not entities


def test_npi_masking(detector):
    text = "Provider NPI: 1234567890 is active"
    masked, entities = detector.scan_and_mask(text)
    assert "[NPI_REDACTED]" in masked
    assert any(e.entity_type == "NPI" for e in entities)


def test_auth_number_masking(detector):
    text = "Prior auth PA-2024-123456 was approved"
    masked, entities = detector.scan_and_mask(text)
    assert "[AUTH_REDACTED]" in masked
    assert any(e.entity_type == "AUTH_NUMBER" for e in entities)


def test_member_id_masking(detector):
    text = "Member ID A1234-567-89 on file"
    masked, entities = detector.scan_and_mask(text)
    assert "[MEMBER_ID_REDACTED]" in masked
    assert any(e.entity_type == "MEMBER_ID" for e in entities)
