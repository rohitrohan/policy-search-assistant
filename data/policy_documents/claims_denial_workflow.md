---
doc_id: POL-003
title: Claims Denial Workflow
category: claims
plan_types:
  - medicare_advantage
  - medicaid
  - commercial
  - all
effective_date: "2025-01-01"
version: "1.5"
---

# Claims Denial Workflow

This document covers common denial codes, agent response scripts, and appeal deadlines by plan type. Reference this when a member calls about a denied claim.

## Common Denial Codes

### CO-4: Procedure Code Inconsistent with Modifier
**Meaning:** The procedure code submitted does not match the modifier used.
**Agent script:** "I see the claim was denied because the procedure code and modifier don't match. This is typically a billing error. I'll escalate this to our claims review team to verify the correct coding. You should receive an updated explanation of benefits within 10 business days."
**Resolution:** Route to Claims Corrections queue. Provider may need to resubmit with corrected modifier.

### CO-16: Missing or Incomplete Information
**Meaning:** Required information is missing from the claim.
**Agent script:** "The claim was denied because some required information was missing from the submission. I can see that [specific missing field] needs to be provided. The provider will need to resubmit the claim with the complete information."
**Resolution:** Contact provider to resubmit. Common missing items: referring provider NPI, diagnosis pointer, place of service code.

### CO-29: Time Limit for Filing Has Expired
**Meaning:** The claim was received after the filing deadline.
**Agent script:** "Unfortunately, this claim was denied because it was received after our filing deadline. Our policy requires claims to be submitted within [X] days of the date of service. However, if there were extenuating circumstances, the provider can submit a reconsideration request with documentation explaining the delay."
**Filing deadlines by plan type:**
- Medicare Advantage: 365 days from date of service
- Medicaid: 90 days from date of service
- Commercial: 180 days from date of service

### CO-96: Non-Covered Charge
**Meaning:** The service is not covered under the member's plan.
**Agent script:** "This claim was denied because the service is not covered under your current plan. Let me review your benefits to confirm. [Review benefits.] If you believe this service should be covered, you have the right to file an appeal. Would you like me to walk you through the appeal process?"
**Resolution:** Verify against benefits document (POL-001). If coverage exists, escalate for reprocessing.

### CO-97: Payment Adjusted — Benefit for This Service Has Been Previously Paid
**Meaning:** Duplicate claim or benefit already paid for this service.
**Agent script:** "I see this claim was adjusted because the benefit for this service was already paid on a previous claim. Let me look at your recent claims to identify the original payment. [Review claim history.] It appears the original claim [claim number] was paid on [date]."
**Resolution:** Review claim history. If not a true duplicate, submit for reprocessing with documentation distinguishing services.

### CO-197: Precertification/Authorization/Notification Absent
**Meaning:** Required prior authorization was not obtained before the service.
**Agent script:** "This claim was denied because prior authorization was not obtained before the service was performed. Some services require advance approval — I can check if this service needed prior authorization. [Check PA requirements per POL-002.] If the provider believed this was an emergency, they can submit a retroactive authorization request."
**Resolution:** Check if PA was required per POL-002. If emergency, initiate retro-auth. If PA was obtained but not linked, escalate to claims with auth number.

## Appeal Deadlines by Plan Type

| Plan Type | First-Level Appeal | External Review | Special Notes |
|-----------|-------------------|-----------------|---------------|
| Medicare Advantage | 60 days | 60 days from first-level decision | Additional federal appeal rights (see POL-002) |
| Medicaid | 90 days | 120 days | State fair hearing available |
| Commercial | 180 days | 60 days from first-level decision | Varies by state law |

## Escalation Paths

### When to Escalate to Claims Review
- Member disputes denial and requests appeal
- Agent identifies potential billing error
- Duplicate denial on non-duplicate services
- Authorization was obtained but claim still denied

### When to Escalate to Supervisor
- Member is upset and requests supervisor
- Denial involves emergency services
- Member reports financial hardship
- Denial affects ongoing treatment plan

## Agent Checklist for Denial Calls

1. Pull up the claim using claim number or date of service
2. Identify the denial code and reason
3. Explain the denial reason in plain language
4. Check if the denial is correct (verify benefits, PA status)
5. If incorrect: initiate reprocessing
6. If correct: explain appeal rights and offer to start appeal
7. Document the call in CRM with denial code and resolution
8. If appeal initiated: provide appeal reference number and timeline
