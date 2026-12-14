# DATASTORY
## Software Requirements Specification (SRS)
**Product:** AI-Powered Data Analytics & Storytelling Platform  
**Document Version:** 1.1  
**Date:** 14 December 2026  
**Project Type:** Full-Stack Web Application  
**Platform:** Web (Desktop and Mobile Responsive)  
**Companion document:** DataStory Project Documentation Pack v1.1 (FDD, TDD, architecture, tests)

## Revision History

| Version | Date | Changes |
|---|---|---|
| 1.0 | 13 Dec 2026 | First draft. |
| 1.1 | 14 Dec 2026 | Aligned with the Documentation Pack: Supabase Auth, dataset versions table, owner_id on all tables, background jobs. Fixed the MVP list so it matches the scope. Clarified MVP outlier detection vs future ML anomaly detection. Added processing limits, PDF chart rendering, AI privacy, prompt-injection and CSV-injection controls, date/currency handling, AI usage limits, and missing test cases. Removed scikit-learn from the MVP stack. |

## Decisions Recorded in v1.1

| Decision | Choice |
|---|---|
| Authentication | Supabase Auth (handles password hashing, email verification and password reset). FastAPI verifies the Supabase access token on every private request. |
| File formats | CSV, XLSX and XLS are all supported in the MVP (.xls via the `xlrd` library). |
| Box plots | Kept. Quartiles are computed by the backend and drawn with a custom chart component (Recharts has no built-in box plot). |
| Starting limits | 20 MB per file, 100,000 rows, 200 columns, 60-second processing timeout (configurable). |
| Default date format | DD/MM/YYYY, changeable per user and per column. |

---

# 1. Project Overview

## 1.1 Introduction

DataStory is an AI-powered web application that transforms raw datasets into meaningful insights, interactive visualisations and easy-to-understand analytical reports.

The platform allows users to upload CSV and Excel files without requiring prior knowledge of programming, SQL or advanced data analytics.

After uploading a dataset, DataStory automatically:
- Understands the structure and type of data.
- Identifies missing values, duplicates and inconsistencies.
- Performs statistical analysis.
- Discovers patterns, trends and anomalies.
- Generates relevant interactive charts.
- Produces natural-language explanations of findings.
- Allows users to ask questions about their uploaded data.
- Generates downloadable analytical reports.

## 1.2 Problem Statement

Many individuals and small businesses collect large amounts of data but struggle to interpret it.

Traditional data analysis often requires:
- Knowledge of Excel formulas.
- Understanding of statistical methods.
- Experience with tools such as Power BI or Tableau.
- Manual creation of charts and reports.
- Technical knowledge of SQL or Python.

This creates a barrier for non-technical users.

DataStory aims to simplify the entire process by providing an automated data analysis experience through an easy-to-use web interface.

## 1.3 Proposed Solution

Develop a web-based analytics platform where users can upload a dataset and receive a complete analytical dashboard with charts, statistical summaries and AI-generated explanations.

The application should convert raw data into actionable information through an automated workflow.

## 1.4 Target Audience

1. College students and researchers.
2. Business analysts.
3. Small business owners.
4. Marketing professionals.
5. Financial analysts.
6. HR professionals.
7. Individuals interested in understanding datasets.

---

# 2. Project Objectives

The primary objectives are:

1. Simplify data analysis for non-technical users.
2. Automate repetitive data-cleaning tasks.
3. Generate meaningful insights from uploaded datasets.
4. Create visual representations of complex information.
5. Allow users to interact with datasets using natural language.
6. Reduce the time required to create analytical reports.
7. Provide a central platform for managing and analysing multiple datasets.

---

# 3. Scope of the Application

## 3.1 Features Included

The first version of DataStory will include:

- User registration and login.
- CSV and Excel file uploads.
- Dataset preview.
- Automatic data profiling.
- Data cleaning suggestions.
- Statistical analysis.
- Automatic chart generation.
- AI-generated insights.
- Ask Your Data conversational interface.
- Interactive analytics dashboard.
- Report generation and PDF export.
- Saved analysis history.
- Responsive user interface.

## 3.2 Features Excluded from Initial Version

The following features can be considered for future releases:

- Direct integration with enterprise databases.
- Real-time streaming analytics.
- Collaborative multi-user dashboards.
- Advanced machine-learning model training.
- Live integrations with ERP and CRM systems.
- Native Android and iOS applications.

---

# 4. Functional Requirements

## FR-01: User Authentication

The application must provide secure user authentication.

**Features:**
- User registration using name, email and password.
- Login and logout functionality.
- Password hashing.
- Email verification.
- Password reset.
- Protected user dashboard.
- Individual user workspaces.

**Implementation:** Supabase Auth provides registration, hashed password storage, email verification and password reset. The FastAPI backend verifies the Supabase access token (signature, expiry and audience) on every private request.

**Expected behaviour:** Each user must only be able to access their own private datasets and reports.

## FR-02: Dataset Upload

Users must be able to upload datasets.

**Supported formats:**
- CSV (.csv)
- Excel (.xlsx, .xls)

**Requirements:**
- Drag-and-drop file upload.
- Browse files functionality.
- File size validation.
- File format validation.
- Upload progress indicator.
- Error messages for unsupported or corrupted files.
- Dataset upload history.
- File signature check (the file's first bytes must match its extension), not only the extension.

**Limits (configurable):** 20 MB per file, 100,000 rows, 200 columns.

**Expected behaviour:** After successful upload, the application should process the file and display a dataset preview.

## FR-03: Dataset Preview

Users should be able to inspect their uploaded data before analysis.

**Features:**
- Display rows and columns.
- Display column names.
- Identify column data types.
- Show total records.
- Show total columns.
- Search within the dataset.
- Pagination for large datasets.
- Display a sample of uploaded records.

**Expected behaviour:** Users should understand what information their dataset contains before proceeding.

## FR-04: Automatic Data Profiling

The system should automatically examine the uploaded dataset.

It must identify:

1. Total rows and columns.
2. Numerical columns.
3. Categorical columns.
4. Date and time columns.
5. Missing values.
6. Duplicate records.
7. Unique values.
8. Minimum and maximum values.
9. Mean, median and standard deviation.
10. Potential outliers, using the 1.5 × IQR rule (values below Q1 − 1.5·IQR or above Q3 + 1.5·IQR).

**Definitions:** `Duplicate records` counts the extra copies of a row: two identical rows count as 1 duplicate, which is the number of rows that "Remove duplicates" would delete. `Standard deviation` is the sample standard deviation.

**Date handling:** Text columns are detected as dates when at least 90% of their values parse as dates. Ambiguous dates such as 03/04/2026 are read as DD/MM/YYYY by default; the user can change this per column.

The results should be displayed in a dedicated Data Profile section.

## FR-05: Data Cleaning

The application should help users identify and correct data-quality problems.

**Features:**
- Detect missing values.
- Detect duplicate records.
- Identify inconsistent formatting.
- Identify invalid data types.
- Suggest appropriate corrections.
- Allow users to remove duplicates.
- Allow users to fill or remove missing values.
- Preview changes before applying them.

**Important:** Original uploaded data must remain unchanged. Cleaning should operate on a separate working copy.

Users must be able to review and approve modifications. Every applied operation creates a new dataset version and is recorded in that version's transformation log.

## FR-06: Automated Data Analysis

The application must analyse datasets and calculate relevant statistics.

**Numerical analysis:**
- Sum.
- Average.
- Median.
- Minimum and maximum.
- Standard deviation.
- Variance.
- Correlation.

**Categorical analysis:**
- Frequency distribution.
- Most common category.
- Least common category.
- Category-wise comparisons.

**Time-based analysis:**
- Monthly trends.
- Yearly trends.
- Growth and decline.
- Period comparisons.

The application should select relevant analytical methods based on the uploaded data.

**Number formatting:** Currency values are shown with the ₹ symbol by default, with Indian digit grouping (1,00,000) as a user setting.

## FR-07: Automatic Chart Generation

The application should recommend and generate visualisations based on the dataset.

**Supported visualisations:**
- Bar charts.
- Line charts.
- Pie charts.
- Donut charts.
- Histograms.
- Scatter plots.
- Area charts.
- Box plots.

**Requirements:**
- Recommend appropriate charts based on column types.
- Allow users to select chart types manually.
- Allow users to choose X-axis and Y-axis columns.
- Support filtering.
- Support sorting.
- Allow chart downloads.
- Provide interactive tooltips.

**Implementation notes:** Histograms are bar charts drawn from bins computed by the backend. Box plots use a custom chart component fed with backend-computed quartiles. Chart downloads (PNG/SVG) use a client-side export library such as `html-to-image`.

## FR-08: AI-Generated Insights

This is one of the application's core features.

The system should generate easy-to-understand explanations based on analytical results.

**Examples:**
- Which product generated the highest revenue?
- Which month recorded the highest sales?
- Which category performed poorly?
- What unusual patterns exist?
- Which region contributes the most to revenue?

**Insight categories:**

1. Positive trends.
2. Negative trends.
3. Unusual observations.
4. Comparisons.
5. Potential opportunities.
6. Data-quality warnings.

**Requirements:**
- Insights must be based on actual dataset calculations.
- AI must not invent statistics.
- Each insight should reference the relevant data.
- Important findings should be highlighted.
- Explanations should use simple language.
- Only aggregated, computed metrics are sent to the AI provider by default, never the raw dataset.
- Column names and cell values are treated as untrusted text in AI prompts (they could contain instructions such as "ignore previous instructions"); AI output is checked against the computed metrics before it is shown.

## FR-09: Ask Your Data

The platform must provide a conversational interface that allows users to ask questions about uploaded datasets.

**Example questions:**
- What is the total revenue?
- Which product generated the highest sales?
- Compare sales between Delhi and Mumbai.
- Show the top five products.
- Which month had the lowest revenue?
- Identify unusual sales patterns.

**Expected workflow:**

1. User enters a natural-language question.
2. The system identifies the intent.
3. The question is converted into a safe analytical operation.
4. Python performs the calculation using the dataset.
5. The system generates a text explanation.
6. A relevant chart is generated when appropriate.
7. The answer is displayed in the conversation.

**Additional requirements:**
- Maintain conversation history within an analysis session.
- Allow follow-up questions.
- Display errors when a question cannot be answered.
- Prevent AI from generating unsupported conclusions.
- Ensure queries only access the current user's authorised dataset.
- Map each question to one operation from a fixed allowlist with validated arguments. Never execute model-generated Python or SQL.
- Apply a per-user limit on questions (for example 50 per day) to control AI cost and abuse.

## FR-10: Analytics Dashboard

After analysis, the user should receive a central dashboard.

**Dashboard components:**

- Dataset overview.
- Key performance indicators.
- Statistical summary.
- Interactive charts.
- AI-generated insights.
- Data-quality overview.
- Filters and sorting.
- Ask Your Data section.

Users should be able to customise and save their dashboard.

## FR-11: Report Generation

Users must be able to generate analytical reports.

**Report contents:**
- Report title.
- Dataset information.
- Analysis summary.
- Important statistics.
- Charts and graphs.
- AI-generated insights.
- Data-quality findings.
- Final observations.

**Export formats:**
- PDF.
- CSV for cleaned data.

The generated report should have a professional layout suitable for business presentations and academic use.

**Implementation:** PDF reports are built on the server. Charts in the PDF are rendered server-side (for example with matplotlib) from the same verified numbers as the dashboard, and the PDF is assembled with a library such as WeasyPrint or ReportLab.

**CSV export safety:** Text cells beginning with `=`, `+`, `-`, `@`, tab or carriage return are prefixed with an apostrophe so spreadsheet apps do not run them as formulas (CSV injection).

## FR-12: Saved Projects and History

Users should be able to manage previous analyses.

**Features:**
- Save analysis sessions.
- Rename projects.
- Delete projects.
- Reopen previous dashboards.
- View upload dates.
- View analysis history.
- Download previous reports.

---

# 5. User Interface and Page Requirements

The application should have a modern SaaS-style design.

## 5.1 Landing Page

The landing page should contain:

- DataStory logo and navigation.
- Clear headline explaining the product.
- Short product description.
- Upload dataset call-to-action (leads to sign-up, since uploading requires an account).
- How it works section.
- Feature highlights.
- Example analytics dashboard.
- Footer with useful links.

Suggested headline:

"Your Data Has a Story. Let's Discover It."

## 5.2 Authentication Pages

- Sign-up page.
- Login page.
- Forgot password page.

## 5.3 Main Dashboard

The dashboard should contain a sidebar with:

- Overview.
- My Datasets.
- New Analysis.
- Saved Reports.
- Analysis History.
- Settings.
- User Profile.

The main content should show:
- Welcome message.
- Recent datasets.
- Recent analyses.
- Quick upload button.
- Usage statistics: number of datasets, analyses, reports and questions asked.

## 5.4 Upload Page

The upload page should have:
- Drag-and-drop upload area.
- Supported file information.
- Upload progress.
- File validation messages.
- Continue to analysis button.

## 5.5 Analysis Workspace

The analysis workspace should have separate sections:

1. Overview.
2. Data Profile.
3. Data Cleaning.
4. Visualisations.
5. AI Insights.
6. Ask Your Data.
7. Export Report.

## 5.6 Design Guidelines

**Design direction:** Minimal, modern and professional SaaS interface.

- Clean layouts.
- Consistent spacing.
- Readable typography.
- Professional charts.
- Subtle animations.
- Responsive design.
- Light and dark modes.
- Clear loading and error states.
- Accessibility target: WCAG 2.1 level AA (keyboard navigation, visible focus, sufficient contrast, labelled form fields).

Avoid unnecessary visual clutter.

---

# 6. Technical Requirements

## 6.1 Recommended Technology Stack

**Frontend**
- Next.js.
- React.
- TypeScript.
- Tailwind CSS.
- Recharts.

**Backend**
- Python.
- FastAPI.
- REST APIs.

**Data Processing**
- Pandas.
- NumPy.
- SciPy.
- openpyxl (.xlsx) and xlrd (.xls) for Excel parsing.
- Scikit-learn is not needed for the MVP; it may be added with the future ML features in section 13.

**Background Jobs**
- Small files are processed synchronously in the MVP.
- A job queue (Celery or RQ with Redis) is introduced before larger files are supported.

**Report Generation**
- matplotlib for server-side chart images.
- WeasyPrint or ReportLab for PDF assembly.

**Database and Authentication**
- PostgreSQL (managed by Supabase).
- Supabase Auth for sign-up, sign-in, email verification and password reset.
- Row Level Security (RLS) policies so each user can only read and write their own rows.

**AI Integration**
- LLM API for natural-language insights.
- Structured tool/function calling for dataset questions.

**File Storage**
- Supabase Storage or another private object-storage service.

**Deployment**
- Vercel for frontend.
- Render or another Python-compatible hosting platform for backend.

**Version Control**
- Git.
- GitHub.

## 6.2 High-Level System Architecture

User Interface (Next.js) communicates with the FastAPI backend through REST APIs.

The backend validates uploaded files, processes the dataset through Pandas and performs statistical analysis.

The analytical results are passed to the AI service to generate explanations.

The frontend receives the structured results and displays the final dashboard.

## 6.3 Suggested Architecture

Frontend → Backend API → File Validation → Data Processing → Statistical Analysis → AI Insight Generation → Dashboard → Report Export.

---

# 7. Database Requirements

The application should use a relational database.

Suggested tables (user accounts themselves live in Supabase's `auth.users` table):

## profiles
- id (same as the Supabase user id)
- display_name
- date_format
- created_at

## datasets
The original upload. It is never modified.
- id
- owner_id
- file_name
- file_type
- size_bytes
- row_count
- column_count
- storage_key
- status (uploaded, processing, ready, failed)
- error_code
- created_at

## dataset_versions
Version 1 is the original; each approved cleaning step creates a new version.
- id
- dataset_id
- owner_id
- version_number
- parent_version_id
- storage_key
- transformation_log
- created_at

## analyses
Linked to a dataset **version**, so charts and reports can always be reproduced.
- id
- owner_id
- dataset_version_id
- name
- status
- profile_json
- metrics_json
- created_at
- updated_at

## reports
- id
- analysis_id
- owner_id
- name
- format (pdf, csv)
- storage_key
- status
- created_at

## chat_messages
- id
- analysis_id
- owner_id
- role (user, assistant)
- content
- evidence_json (which computed metrics the answer used)
- created_at

## dashboard_configs
- id
- analysis_id
- owner_id
- config_json
- created_at
- updated_at

## usage_events
Used for usage statistics and AI question limits.
- id
- owner_id
- kind (upload, analysis, question, report)
- created_at

All database relationships must enforce appropriate ownership and access restrictions. Every table carries `owner_id`, and Row Level Security policies restrict each row to its owner.

---

# 8. Non-Functional Requirements

## 8.1 Performance
- Dashboard pages should load efficiently.
- Uploads should display progress.
- Data processing should run asynchronously for larger files.
- Long-running operations should provide status updates.
- Large datasets should use pagination and appropriate processing limits.

## 8.2 Security
- Secure authentication.
- Password hashing.
- HTTPS.
- File type and content validation.
- File size limits.
- Protection against malicious uploads.
- User-level data access controls.
- Secure handling of API keys.
- Protection against SQL injection.
- Private dataset storage, with short-lived signed URLs for downloads.
- Do not execute formulas, macros or embedded scripts from uploaded files.
- Do not send raw datasets to the AI provider by default; send only the minimum aggregated metrics needed.
- Treat dataset text as untrusted input in AI prompts (prompt-injection protection).
- Neutralise formula-like cells in CSV exports (CSV-injection protection).
- Rate-limit AI questions per user.
- Log operational events without logging raw dataset contents.

## 8.3 Reliability
- Handle corrupted files gracefully.
- Display meaningful error messages.
- Prevent accidental loss of original datasets.
- Maintain analysis status.
- Handle AI service failures without losing completed statistical results.

## 8.4 Scalability
- Modular backend architecture.
- Separate data processing from request handling.
- Background processing for large datasets.
- Efficient database queries.
- Ability to add new analytical modules.

## 8.6 Processing Limits (configurable)
- Maximum file size: 20 MB.
- Maximum rows: 100,000.
- Maximum columns: 200.
- Processing timeout: 60 seconds per job.
- These values should be reviewed against the memory of the chosen hosting plan before launch.

## 8.7 Privacy and Data Retention
- Datasets, reports and chat history are private to their owner by default.
- Deleting an analysis deletes its derived files, reports and chat history.
- A retention period for inactive uploads must be decided before public launch.
- A privacy notice must explain what data is stored, what is sent to the AI provider, and how users can delete their data.

## 8.5 Usability
- Simple navigation.
- Beginner-friendly terminology.
- Clear explanations.
- Responsive layouts.
- Accessible interface components.

---

# 9. Data Processing and AI Accuracy Requirements

This section is especially important.

DataStory must distinguish between mathematical calculations and AI-generated explanations.

**Rule 1:** Python should perform all numerical calculations.

**Rule 2:** AI should interpret verified analytical results rather than independently inventing statistics.

**Rule 3:** Every generated insight should be traceable to the underlying dataset.

**Rule 4:** The application should distinguish correlation from causation.

**Rule 5:** When data is insufficient, the system should clearly communicate the limitation.

**Rule 6:** The system should never silently modify the original uploaded dataset.

---

# 10. Testing Requirements

The following tests must be performed before deployment.

## Functional Testing
- Registration and login.
- File upload.
- Dataset preview.
- Data cleaning.
- Statistical calculations.
- Chart generation.
- AI insights.
- Natural-language queries.
- PDF report generation.
- Logout, password reset and email verification.
- Dataset search and pagination.
- Manual chart type and axis selection, and chart download.
- Dashboard save and reopen.
- Project rename and delete.
- Cleaned CSV export.

## Edge Case Testing
- Empty datasets.
- Corrupted Excel files.
- Unsupported file formats.
- Very large files.
- Missing values.
- Duplicate records.
- Incorrect data types.
- Datasets with thousands of rows.
- Columns with mixed values.
- AI service unavailable.
- Ambiguous date formats (DD/MM vs MM/DD).
- Cells containing formulas or formula-like text.
- Column names or cells containing prompt-injection text.

## Security Testing
- Unauthorised dataset access.
- Invalid file uploads.
- Authentication failures.
- Access-control validation.
- Changing an id in the URL or API request cannot reveal another user's data.
- CSV export does not produce runnable formulas.
- AI question rate limit is enforced.

## UI Testing
- Desktop responsiveness.
- Mobile responsiveness.
- Navigation.
- Loading states.
- Error states.
- Light and dark mode.
- Keyboard navigation and screen-reader labels.

---

# 11. Development Roadmap

The application should be developed incrementally.

## Phase 1: Foundation
- Set up Next.js frontend.
- Set up FastAPI backend.
- Configure database.
- Build authentication.
- Create landing page and dashboard.

## Phase 2: Dataset Management
- Implement file upload.
- Implement CSV and Excel parsing.
- Create dataset preview.
- Add dataset storage.
- Implement file validation.

## Phase 3: Data Intelligence
- Implement automatic profiling.
- Implement missing-value detection.
- Implement duplicate detection.
- Add statistical calculations.
- Implement data cleaning.

## Phase 4: Visual Analytics
- Implement automatic chart recommendations.
- Build interactive charts.
- Create KPI cards.
- Add dashboard filters.
- Implement dashboard saving.

## Phase 5: AI Integration
- Integrate AI API.
- Implement insight generation.
- Develop Ask Your Data.
- Add follow-up questions.
- Validate AI-generated responses against calculated results.

## Phase 6: Reporting
- Implement PDF export.
- Add cleaned CSV export.
- Create report templates.
- Add analysis history.

## Phase 7: Testing and Deployment
- Perform functional testing.
- Perform security testing.
- Optimise performance.
- Deploy frontend and backend.
- Configure production environment.
- Publish GitHub repository and documentation.

---

# 12. Minimum Viable Product (MVP)

The first public version should focus on the following essential functionality:

1. User registration and login.
2. CSV and Excel upload.
3. Dataset preview.
4. Automatic data profiling.
5. Missing-value and duplicate detection, and cleaning on a separate working copy.
6. Statistical analysis.
7. Automatic chart generation.
8. AI-generated insights.
9. Ask Your Data.
10. PDF report and cleaned CSV export.
11. Saved analyses and history (save, reopen, rename, delete).
12. Dashboard customisation and saving.

Advanced integrations and collaborative features should be introduced after the MVP is stable.

---

# 13. Future Enhancements

Potential features for future versions:

- Google Sheets integration.
- Direct database connections.
- Power BI-style custom dashboards.
- Predictive analytics.
- Machine-learning model recommendations.
- ML-based anomaly detection (the MVP uses the statistical IQR rule from FR-04).
- Multi-dataset comparisons.
- Team collaboration.
- Public dashboard sharing.
- Scheduled report generation.
- Industry-specific analytics templates.

---

# 14. Project Success Criteria

The project will be considered successful when:

1. Users can upload valid CSV and Excel datasets.
2. The application correctly identifies dataset structure.
3. Statistical calculations produce verified results.
4. Users can identify and clean common data-quality issues.
5. Relevant interactive charts are generated.
6. AI insights accurately reflect the underlying data.
7. Users can ask questions and receive data-grounded answers.
8. Users can export professional analytical reports.
9. User data remains private and secure.
10. The application works reliably on desktop and mobile browsers.

---

# 15. Final Product Vision

DataStory aims to make data analytics accessible to everyone, regardless of their technical background.

The ultimate goal is to create a platform where users do not need to manually analyse spreadsheets, write complex queries or understand advanced statistical tools.

They simply upload their data, explore the generated visualisations, ask questions and discover insights.

**DataStory — Don't Just See Data. Understand Its Story.**