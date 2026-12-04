ALTER TABLE user_feedback DROP CONSTRAINT user_feedback_category_check;
ALTER TABLE user_feedback ADD CONSTRAINT user_feedback_category_check
    CHECK (category IN ('planning','wrong_poi','expired_fact','time_conflict','rejected_proposal','account','knowledge','other'));
