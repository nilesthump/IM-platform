LOCK TABLE group_presentations, group_presentation_receipts IN ACCESS EXCLUSIVE MODE;
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM group_presentations)
       OR EXISTS (SELECT 1 FROM group_presentation_receipts) THEN
        RAISE EXCEPTION '0006 rollback would discard group presentation revisions or receipts';
    END IF;
END $$;

DROP TABLE group_presentation_receipts;
DROP FUNCTION reject_presentation_receipt_mutation();
DROP TABLE group_presentations;
