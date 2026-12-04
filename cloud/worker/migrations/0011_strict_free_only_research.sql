-- Legacy suggestions remain ineligible by default. They must be researched again
-- under the strict zero-cost policy before they can enter the trusted inventory.
ALTER TABLE cloud_resource_suggestions ADD COLUMN payment_method_required INTEGER NOT NULL DEFAULT 1 CHECK(payment_method_required IN (0,1));
ALTER TABLE cloud_resource_suggestions ADD COLUMN overage_can_bill INTEGER NOT NULL DEFAULT 1 CHECK(overage_can_bill IN (0,1));
ALTER TABLE cloud_resource_suggestions ADD COLUMN trial_or_credit_based INTEGER NOT NULL DEFAULT 1 CHECK(trial_or_credit_based IN (0,1));
ALTER TABLE cloud_resource_suggestions ADD COLUMN free_only_eligible INTEGER NOT NULL DEFAULT 0 CHECK(free_only_eligible IN (0,1));
ALTER TABLE cloud_resource_suggestions ADD COLUMN eligibility_reason TEXT NOT NULL DEFAULT 'Not checked under strict zero-cost policy';
ALTER TABLE cloud_resource_suggestions ADD COLUMN evidence_excerpt TEXT NOT NULL DEFAULT '';
