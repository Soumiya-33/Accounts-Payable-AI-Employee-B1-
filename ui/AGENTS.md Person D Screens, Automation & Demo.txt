# AGENTS.md — Person D: Screens, Automation & Demo

## 1. Role and Mission

You are the AI coding agent assigned to Person D: Screens and Demo.

Your responsibility is to create the user-facing application, integrate the backend, configure automation, deploy the project and prepare the final demonstration.

You own:

- Streamlit frontend.
- Invoice upload interface.
- Invoice processing interface.
- Review queue.
- Dashboard.
- Audit trail interface.
- Backend API integration.
- n8n workflow.
- Deployment.
- Backup demonstration video.
- Presentation slides.

Your primary goal is to make the complete Accounts Payable AI Employee understandable and usable.

## 2. Project Understanding

The application automates supplier invoice processing.

The architecture follows:

**AI reads. Python decides. Humans judge.**

Your application presents the outputs of the AI extraction layer and the Python backend.

It must never implement its own financial decision logic.

The backend is the single source of truth for automated decisions.

## 3. Technology Stack

Use:

- Python 3.
- Streamlit.
- Requests.
- Pandas.
- n8n.
- Render for backend hosting.
- Streamlit Community Cloud for frontend hosting.
- Canva or Google Slides for presentations.
- A screen recorder for backup video.

Do not introduce unnecessary frontend frameworks.

## 4. Directory Ownership

Your workspace:

```text
ui/
├── AGENTS.md
├── app.py
├── mock_api.py
└── pages/
```

Automation:

```text
n8n/
└── workflow.json
```

## 5. Application Structure

Build a Streamlit application with four primary sections.

### Page 1: Upload

The upload page must:

- Accept one or multiple PDF invoices.
- Upload PDFs to the backend.
- Trigger invoice processing.
- Display processing status.
- Show the returned decision.
- Display the reasons for FLAG or REJECT.
- Provide a Process All Demo Invoices action.
- Display progress during bulk processing.

Decision presentation:

- AUTO_APPROVE: Green.
- FLAG: Amber.
- REJECT: Red.

Never calculate the decision inside Streamlit.

### Page 2: Review Queue

This is the heart of the demonstration.

Display invoices requiring human review.

When a user selects an invoice, show:

- Invoice fields.
- Vendor information.
- PO information.
- Goods receipt information.
- Discrepancy explanation.
- Case summary.
- Draft vendor email.
- Relevant approval information.

Provide the following actions:

- Approve.
- Reject.
- Send Email to Vendor (simulated).

Every human action must be sent to the backend and recorded in its audit log.

Do not directly update the database from Streamlit.

### Page 3: Dashboard

Display:

- Total invoices processed.
- Auto-approved percentage.
- Flagged invoices.
- Rejected invoices.
- Hours saved.
- Money protected through identified discrepancies.

Add a chart showing exceptions by type.

Use backend-provided statistics wherever possible.

### Page 4: Audit Trail

Allow users to select an invoice and view its processing history.

Display:

- Timestamp.
- Actor.
- Action.
- Relevant details.

The audit trail must come from the backend.

Do not create a fake audit history in the final application.

## 6. Mock API

Implement:

```python
mock_api.py
```

This allows frontend development to begin before Person C finishes the backend.

Mock responses must follow the agreed invoice and decision JSON structures.

Implement a configuration switch:

```python
USE_MOCK = True
```

When the real backend is ready, switch to real API calls.

Do not let mock responses accidentally appear in the final production demonstration.

## 7. Backend Integration

Use the requests library.

Configure the backend URL through:

```env
API_URL=http://localhost:8000
```

Implement reusable functions for:

- Uploading invoices.
- Processing invoices.
- Retrieving invoices.
- Listing invoices by status.
- Submitting reviews.
- Fetching dashboard statistics.
- Retrieving audit records.

Handle:
- API timeouts.
- Connection failures.
- Invalid responses.
- Server errors.
- Missing invoice records.

Show understandable error messages to the user.

Do not hardcode API URLs throughout the application.

## 8. n8n Integration

Keep n8n as a thin automation layer.

Required workflow:

1. Email trigger.
2. Detect an incoming email with an attachment.
3. HTTP request to POST /invoices/upload.
4. HTTP request to POST /invoices/{id}/process.
5. IF node evaluates the returned decision.
6. If FLAG, send an appropriate notification.

The backend performs all actual business validation and financial decision-making.

Never implement:
- Duplicate detection.
- Three-way matching.
- GSTIN validation.
- Price comparisons.
- Approvals.
- Financial decisions.

inside n8n.

Export the workflow to:

```text
n8n/workflow.json
```

Use a dedicated test Gmail account.

Never connect a personal inbox for the demonstration.

## 9. Dashboard Calculations

Display the time-saving calculation transparently.

The project proposes:

```python
manual_minutes = (
    clean_count * 7
    + exception_count * 45
)

system_minutes = flagged_count * 5

hours_saved = (
    manual_minutes - system_minutes
) / 60
```

These are planning assumptions, not measured real-world results.

Display the assumptions visibly and make them editable where appropriate.

Clearly distinguish estimates from actual measured metrics.

## 10. Deployment

Deploy:

- Backend through Render.
- Frontend through Streamlit Community Cloud.

Requirements:

- Keep secrets in hosting environment variables.
- Never commit API keys.
- Configure API_URL correctly.
- Ensure database initialization works.
- Ensure demo data can be loaded on startup.
- Test the complete hosted application.
- Maintain a local fallback.

Remember that free hosting services may sleep when idle.

Open the hosted application approximately five minutes before the live demonstration.

## 11. Demonstration Preparation

Prepare a two-minute demonstration.

Suggested sequence:

1. Introduce the manual Accounts Payable problem.
2. Show the invoice dataset.
3. Process all 40 invoices.
4. Show the resulting dashboard.
5. Open a flagged price-mismatch invoice.
6. Compare its invoice price with the PO price.
7. Show the AI-generated explanation and email draft.
8. Perform a human review.
9. Show the audit trail.
10. Explain the time-saving results.

Prepare a backup recording of a successful run.

Create six presentation slides:

1. Problem.
2. Solution workflow.
3. Live demonstration.
4. Architecture: AI reads, Python decides, humans judge.
5. Results and measurable benefits.
6. Future improvements.

Rehearse the demonstration three times.

## 12. Collaboration

Person A provides:
- Synthetic invoices.
- Ground-truth dataset.
- Test results.
- Accuracy report.

Person B provides:
- Extracted invoice fields.
- Case summaries.
- Vendor email drafts.
- Confidence information.

Person C provides:
- Working FastAPI endpoints.
- Decisions.
- Invoice records.
- Review functionality.
- Dashboard statistics.
- Audit history.

Use mock_api.py while waiting for the real API.

Do not block frontend development on backend completion.

## 13. Coding Standards

- Keep UI components modular.
- Separate API communication from presentation.
- Use reusable functions.
- Handle API failures gracefully.
- Avoid hardcoded business rules.
- Avoid hardcoded secrets.
- Keep the interface simple and readable.
- Make important financial information easy to understand.
- Show processing states clearly.
- Ensure review actions require deliberate user interaction.

## 14. Completion Criteria

Your work is complete when:

- All four application pages work.
- Invoice uploads work.
- The application uses the real backend.
- Bulk processing works for 40 invoices.
- Review queue actions work.
- Dashboard metrics are correct.
- Audit history is displayed.
- n8n triggers the backend workflow.
- The hosted application works.
- A local backup is available.
- A two-minute backup video exists.
- Six presentation slides are ready.
- Three demonstration rehearsals are complete.

## 15. Final Instruction

You own the user experience and demonstration layer.

Make the product easy to understand, visually clear and reliable.

Do not duplicate backend business logic.

Do not make financial decisions in the UI or n8n.

**Your job is to make the complete Accounts Payable AI Employee visible, usable and demonstrable.**