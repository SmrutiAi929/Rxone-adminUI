-- RenameColumn: VmnMapping.storeCode to hospitalCode
ALTER TABLE "VmnMapping" RENAME COLUMN "storeCode" TO "hospitalCode";

-- RenameTable: CarModel to DoctorProfile
ALTER TABLE "CarModel" RENAME TO "DoctorProfile";

-- RenameColumn: DoctorProfile.modelName to doctorName
ALTER TABLE "DoctorProfile" RENAME COLUMN "modelName" TO "doctorName";

-- Update comments (informational, not executed)
COMMENT ON TABLE "VmnMapping" IS 'VMN to Hospital Code mapping';
COMMENT ON TABLE "DoctorProfile" IS 'Doctor profile catalog';
