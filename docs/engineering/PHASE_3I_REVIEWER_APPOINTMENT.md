# Phase 3I independent reviewer appointment

Complete this form before the project owner shares the local review packet. The reviewer must be a real, willing person; an AI system is not an independent human reviewer. The private packet may not be sent through chat, email, an issue tracker, a public website, or unapproved cloud storage.

## Reviewer statement

- **Name or authorized pseudonym:**
- **Professional role:**
- **Relevant experience with local business research, website evidence, or commercial qualification:**
- **Relationship to the LeadMap project, its developers, and the participating businesses:**
- **I am willing to participate and will make my own judgments:** Yes / No
- **I confirm I can provide an independent assessment and have disclosed relevant relationships:** Yes / No
- **I accept the local-only handling, no-contact, restricted-storage, and existing pilot deletion/retention restrictions:** Yes / No
- **Reviewer signature or approved pseudonym attestation:**
- **Date (UTC):**

## Owner appointment

Complete this section only after confirming the reviewer is real, willing, and sufficiently independent.

- **Owner decision:** Appointed / Not appointed
- **Owner appointment reference:**
- **Authorized local review session:** Yes / No
- **Owner name or authorized pseudonym:**
- **Owner signature:**
- **Date (UTC):**

After signing, the owner should create a private appointment receipt based on [`phase3i-appointment-record.template.json`](review/phase3i-appointment-record.template.json). Set `owner_decision` to `appointed`, both owner confirmation fields to `true`, enter the same reviewer name/pseudonym and appointment reference, and record the UTC date. Keep the receipt with the pilot files and provide it to the reviewer with the packet only after the appointment is complete. The binder checks that the receipt matches the review submission; the owner must still verify the signed appointment form.

If any response is missing or independence is not credible, do not provide the packet. Preserve the enrollment and prediction manifests unchanged. A reviewer can request an owner-supervised local lookup for identity, operating status, website association, or service fit; such a request is not permission to contact a business or send records to an external search service.

## After appointment

The reviewer uses `review/phase3i-reviewer.html` locally with the appointment receipt, randomized packet, and separate owner-only support file. Save the completed submission only to an approved restricted local location covered by the existing retention/deletion controls. The packet and support file remain private. The owner binds a complete submission to the frozen manifests with `scripts/bind_phase3i_reviews.py`; incomplete, altered, mismatched, or non-independent submissions are rejected.
