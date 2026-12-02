-- ============================================================================
-- Enterprise Developer Intelligence & AI Adoption Analytics System (EDIAAS)
-- DDL Schema Definition Script: sql/create.sql
-- 
-- Course: CSE 4/560 Data Models and Query Language, Fall 2026
-- Institution: University at Buffalo, The State University of New York
-- Instructor: Prof. Shamsad Parvin, PhD
-- 
-- Team Members:
-- 
-- Relational Properties:
--   - 13 Relations strictly conforming to Boyce-Codd Normal Form (BCNF)
--   - Comprehensive Primary, Foreign, Unique, and Check Constraints
--   - Explicit Referential Cascading Actions (CASCADE, RESTRICT, SET NULL)
--   - Optimized B-Tree Indexes for High-Velocity Analytical Joins
-- ============================================================================

-- Step 1: Clean Teardown (in reverse dependency order)
DROP TABLE IF EXISTS audit_transaction_log CASCADE;
DROP TABLE IF EXISTS respondent_role CASCADE;
DROP TABLE IF EXISTS respondent_ai_tool CASCADE;
DROP TABLE IF EXISTS respondent_technology CASCADE;
DROP TABLE IF EXISTS ai_sentiment CASCADE;
DROP TABLE IF EXISTS respondent CASCADE;

DROP TABLE IF EXISTS dim_ai_tool CASCADE;
DROP TABLE IF EXISTS dim_technology CASCADE;
DROP TABLE IF EXISTS dim_role CASCADE;
DROP TABLE IF EXISTS dim_org_size CASCADE;
DROP TABLE IF EXISTS dim_employment CASCADE;
DROP TABLE IF EXISTS dim_education CASCADE;
DROP TABLE IF EXISTS dim_country CASCADE;
DROP TABLE IF EXISTS dim_survey_year CASCADE;

-- ============================================================================
-- Step 2: Global Lookup Dimension Relations (BCNF)
-- ============================================================================

-- 1. Temporal Dimension
CREATE TABLE dim_survey_year (
    survey_year         INT PRIMARY KEY,
    total_responses     INT NOT NULL CHECK (total_responses >= 0),
    has_ai_agent_data   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 2. Geographic Dimension
CREATE TABLE dim_country (
    country_id          SERIAL PRIMARY KEY,
    country_name        VARCHAR(120) NOT NULL UNIQUE,
    macro_region        VARCHAR(60) NOT NULL,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. Educational Credential Dimension
CREATE TABLE dim_education (
    education_id        SERIAL PRIMARY KEY,
    degree_name         VARCHAR(150) NOT NULL UNIQUE,
    degree_rank         SMALLINT NOT NULL CHECK (degree_rank BETWEEN 1 AND 10),
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 4. Employment Status Dimension
CREATE TABLE dim_employment (
    employment_id       SERIAL PRIMARY KEY,
    employment_status   VARCHAR(255) NOT NULL UNIQUE,
    is_full_time        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 5. Organization Size Dimension
CREATE TABLE dim_org_size (
    org_size_id         SERIAL PRIMARY KEY,
    size_range          VARCHAR(60) NOT NULL UNIQUE,
    min_employees       INT CHECK (min_employees >= 0),
    max_employees       INT CHECK (max_employees >= min_employees),
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 6. Developer Professional Role Dimension
CREATE TABLE dim_role (
    role_id             SERIAL PRIMARY KEY,
    role_name           VARCHAR(120) NOT NULL UNIQUE,
    role_domain         VARCHAR(60) NOT NULL,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 7. Technology Stack Catalog Dimension
CREATE TABLE dim_technology (
    tech_id             SERIAL PRIMARY KEY,
    tech_name           VARCHAR(100) NOT NULL UNIQUE,
    tech_category       VARCHAR(60) NOT NULL, -- 'Language', 'Database', 'Cloud Platform', 'Web Framework', 'Tool'
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 8. AI Tools & Agent Catalog Dimension
CREATE TABLE dim_ai_tool (
    ai_tool_id          SERIAL PRIMARY KEY,
    tool_name           VARCHAR(100) NOT NULL UNIQUE,
    tool_category       VARCHAR(60) NOT NULL, -- 'Coding Assistant', 'General Chat/Search', 'Foundation Model', 'Autonomous Agent', 'Orchestration/RAG'
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- Step 3: Core Fact & Sentiment Relations
-- ============================================================================

-- 9. Central Developer Fact Table
CREATE TABLE respondent (
    respondent_id           BIGINT PRIMARY KEY, -- Composite format: YYYY * 1,000,000 + original_response_id
    survey_year             INT NOT NULL,
    original_response_id    INT NOT NULL,
    country_id              INT,
    education_id            INT,
    employment_id           INT,
    org_size_id             INT,
    age_range               VARCHAR(50),
    years_code              NUMERIC(4, 1) CHECK (years_code IS NULL OR years_code >= 0),
    work_exp                NUMERIC(4, 1) CHECK (work_exp IS NULL OR work_exp >= 0),
    work_setting            VARCHAR(120), -- 'Remote', 'Hybrid', 'In-person'
    comp_usd                NUMERIC(14, 2) CHECK (comp_usd IS NULL OR comp_usd >= 0),
    created_at              TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- Foreign Key Constraints with Explicit Referential Actions
    CONSTRAINT fk_resp_year
        FOREIGN KEY (survey_year) REFERENCES dim_survey_year (survey_year)
        ON DELETE RESTRICT,
        
    CONSTRAINT fk_resp_country
        FOREIGN KEY (country_id) REFERENCES dim_country (country_id)
        ON DELETE SET NULL,
        
    CONSTRAINT fk_resp_education
        FOREIGN KEY (education_id) REFERENCES dim_education (education_id)
        ON DELETE SET NULL,
        
    CONSTRAINT fk_resp_employment
        FOREIGN KEY (employment_id) REFERENCES dim_employment (employment_id)
        ON DELETE SET NULL,
        
    CONSTRAINT fk_resp_org_size
        FOREIGN KEY (org_size_id) REFERENCES dim_org_size (org_size_id)
        ON DELETE SET NULL,

    -- Business Logic Check Constraints
    CONSTRAINT chk_exp_consistency
        CHECK (work_exp IS NULL OR years_code IS NULL OR work_exp <= years_code),

    -- Unique Candidate Key (Year + Original Response ID)
    CONSTRAINT uq_year_orig_id
        UNIQUE (survey_year, original_response_id)
);

-- 10. AI Perception & Sentiment Fact Table (1:1 Vertical Decomposition)
CREATE TABLE ai_sentiment (
    respondent_id               BIGINT PRIMARY KEY,
    ai_select                   VARCHAR(255), -- 'Yes', 'No, but plan to', 'No, don’t plan to'
    ai_sent                     VARCHAR(50),  -- 'Favorable', 'Unfavorable', 'Indifferent', 'Neutral'
    ai_acc                      VARCHAR(200), -- 'Highly trust', 'Somewhat trust', 'Somewhat distrust', etc.
    ai_threat                   VARCHAR(50),  -- 'Yes', 'No', 'Unsure'
    ai_complex                  VARCHAR(100), -- 'Well', 'Poorly', 'Neither well nor poorly'
    monthly_token_spend_usd     NUMERIC(10, 2) CHECK (monthly_token_spend_usd IS NULL OR monthly_token_spend_usd >= 0),
    created_at                  TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_sentiment_respondent
        FOREIGN KEY (respondent_id) REFERENCES respondent (respondent_id)
        ON DELETE CASCADE
);

-- ============================================================================
-- Step 4: Bridge / Junction Relations (Resolving 1NF Multi-Value Lists)
-- ============================================================================

-- 11. Respondent <-> Technology Usage & Preference (N:M)
CREATE TABLE respondent_technology (
    respondent_id       BIGINT NOT NULL,
    tech_id             INT NOT NULL,
    usage_type          VARCHAR(30) NOT NULL, -- 'worked_with', 'want_to_work_with', 'admired'
    
    PRIMARY KEY (respondent_id, tech_id, usage_type),
    
    CONSTRAINT fk_rt_respondent
        FOREIGN KEY (respondent_id) REFERENCES respondent (respondent_id)
        ON DELETE CASCADE,
        
    CONSTRAINT fk_rt_technology
        FOREIGN KEY (tech_id) REFERENCES dim_technology (tech_id)
        ON DELETE RESTRICT
);

-- 12. Respondent <-> Specific AI Tool Adoption (N:M)
CREATE TABLE respondent_ai_tool (
    respondent_id       BIGINT NOT NULL,
    ai_tool_id          INT NOT NULL,
    usage_type          VARCHAR(30) NOT NULL, -- 'worked_with', 'want_to_work_with'
    
    PRIMARY KEY (respondent_id, ai_tool_id, usage_type),
    
    CONSTRAINT fk_rait_respondent
        FOREIGN KEY (respondent_id) REFERENCES respondent (respondent_id)
        ON DELETE CASCADE,
        
    CONSTRAINT fk_rait_tool
        FOREIGN KEY (ai_tool_id) REFERENCES dim_ai_tool (ai_tool_id)
        ON DELETE RESTRICT
);

-- 13. Respondent <-> Developer Professional Roles (N:M)
CREATE TABLE respondent_role (
    respondent_id       BIGINT NOT NULL,
    role_id             INT NOT NULL,
    
    PRIMARY KEY (respondent_id, role_id),
    
    CONSTRAINT fk_rr_respondent
        FOREIGN KEY (respondent_id) REFERENCES respondent (respondent_id)
        ON DELETE CASCADE,
        
    CONSTRAINT fk_rr_role
        FOREIGN KEY (role_id) REFERENCES dim_role (role_id)
        ON DELETE RESTRICT
);

-- ============================================================================
-- Step 5: System Audit Relation (Required for Task 6 Failure Handling)
-- ============================================================================

CREATE TABLE audit_transaction_log (
    audit_id            BIGSERIAL PRIMARY KEY,
    transaction_type    VARCHAR(50) NOT NULL, -- 'INSERT_RESPONDENT', 'UPDATE_COMPENSATION', etc.
    status              VARCHAR(30) NOT NULL, -- 'FAILED_VALIDATION', 'ABORTED', 'SUCCESS'
    error_message       TEXT,
    payload_snapshot    JSONB,
    attempted_at        TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- Step 6: Optimized B-Tree & Analytical Indexes (Task 7 Performance Tuning)
-- ============================================================================

-- Foreign Key Lookup Indexes
CREATE INDEX idx_resp_year ON respondent (survey_year);
CREATE INDEX idx_resp_country ON respondent (country_id);
CREATE INDEX idx_resp_education ON respondent (education_id);
CREATE INDEX idx_resp_employment ON respondent (employment_id);
CREATE INDEX idx_resp_org_size ON respondent (org_size_id);
CREATE INDEX idx_resp_comp_usd ON respondent (comp_usd) WHERE comp_usd IS NOT NULL;

-- High-Velocity Junction Indexes (Composite)
CREATE INDEX idx_rt_tech_resp ON respondent_technology (tech_id, respondent_id);
CREATE INDEX idx_rait_tool_resp ON respondent_ai_tool (ai_tool_id, respondent_id);
CREATE INDEX idx_rr_role_resp ON respondent_role (role_id, respondent_id);

-- Filtered Indexes for AI Sentiment Analytics
CREATE INDEX idx_ai_sentiment_trust ON ai_sentiment (respondent_id, ai_acc);
CREATE INDEX idx_ai_sentiment_select ON ai_sentiment (ai_select) WHERE ai_select IS NOT NULL;
