CREATE EXTENSION IF NOT EXISTS dblink;
CREATE OR REPLACE FUNCTION fn_validate_respondent_tx()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_err_msg   TEXT;
    v_payload   JSONB;
    v_audit_sql TEXT;
BEGIN
    -- Rule 1: Professional experience cannot exceed total coding years
    IF NEW.work_exp IS NOT NULL AND NEW.years_code IS NOT NULL AND NEW.work_exp > NEW.years_code THEN
        v_err_msg := format(
            'Integrity Violation: work_exp (%s yrs) exceeds total years_code (%s yrs) for respondent_id %s.',
            NEW.work_exp, NEW.years_code, NEW.respondent_id
        );

    -- Rule 2: Compensation cannot be negative or absurdly corrupted (> $10,000,000)
    ELSIF NEW.comp_usd IS NOT NULL AND (NEW.comp_usd < 0 OR NEW.comp_usd > 10000000) THEN
        v_err_msg := format(
            'Integrity Violation: comp_usd ($%s) is outside valid bounds [0, 10000000] for respondent_id %s.',
            NEW.comp_usd, NEW.respondent_id
        );

    -- Rule 3: Coding years cannot exceed realistic human lifespan bounds
    ELSIF NEW.years_code IS NOT NULL AND NEW.years_code > 70 THEN
        v_err_msg := format(
            'Integrity Violation: years_code (%s yrs) exceeds maximum allowed bound (70 yrs) for respondent_id %s.',
            NEW.years_code, NEW.respondent_id
        );
    END IF;

    -- If any business validation failed, log autonomously and ABORT transaction
    IF v_err_msg IS NOT NULL THEN
        v_payload := jsonb_build_object(
            'respondent_id', NEW.respondent_id,
            'survey_year', NEW.survey_year,
            'years_code', NEW.years_code,
            'work_exp', NEW.work_exp,
            'comp_usd', NEW.comp_usd
        );

        v_audit_sql := format(
            'INSERT INTO audit_transaction_log (transaction_type, status, error_message, payload_snapshot) '
            'VALUES (%L, %L, %L, %L::jsonb)',
            TG_OP || '_RESPONDENT',
            'ABORTED',
            v_err_msg,
            v_payload::text
        );

        -- Autonomous commit via dblink so audit entry survives outer ROLLBACK
        PERFORM dblink_exec('dbname=' || current_database(), v_audit_sql);

        RAISE EXCEPTION '%', v_err_msg
            USING ERRCODE = 'P0001',
                  HINT = 'Transaction aborted by trg_validate_respondent_integrity; failure logged in audit_transaction_log.';
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_validate_respondent_integrity ON respondent;

CREATE TRIGGER trg_validate_respondent_integrity
BEFORE INSERT OR UPDATE ON respondent
FOR EACH ROW
EXECUTE FUNCTION fn_validate_respondent_tx();