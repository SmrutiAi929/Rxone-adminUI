#!/bin/bash
set -e

echo "======================================"
echo "Updating va2withUI to RxOne Healthcare"
echo "======================================"

cd /opt/rxoneadminui/admin-ui

# Backup files
echo "Creating backups..."
cp prisma/seed.ts prisma/seed.ts.backup
cp prisma/schema.prisma prisma/schema.prisma.backup

# Update seed.ts - Users
echo "Updating seed users..."
sed -i 's/username: "SIAdmin"/username: "admin"/g' prisma/seed.ts
sed -i 's/username: "SingleInterface"/username: "user"/g' prisma/seed.ts
sed -i 's/name: "SI Admin"/name: "Admin User"/g' prisma/seed.ts
sed -i 's/name: "Single Interface User"/name: "RxOne User"/g' prisma/seed.ts
sed -i 's/admin@singleinterface.com/admin@rxone.healthcare/g' prisma/seed.ts
sed -i 's/user@singleinterface.com/user@rxone.healthcare/g' prisma/seed.ts
sed -i 's/customerSlug: "singleinterface"/customerSlug: "rxone"/g' prisma/seed.ts

# Update schema.prisma - Healthcare terminology
echo "Updating schema for healthcare..."

# VMN mapping - Store Code → Hospital Code
sed -i 's/Store Code mapping/Hospital Code mapping/g' prisma/schema.prisma
sed -i 's/dealer\/store code/hospital code/g' prisma/schema.prisma
sed -i 's/Dealer\/store code/Hospital code/g' prisma/schema.prisma
sed -i 's/storeCode     String/hospitalCode  String/g' prisma/schema.prisma

# CarModel → DoctorProfile
sed -i 's/Car model catalog/Doctor profile catalog/g' prisma/schema.prisma
sed -i 's/Stores model names, pronunciations, and key features/Stores doctor names, pronunciations, and specializations/g' prisma/schema.prisma
sed -i 's/model CarModel {/model DoctorProfile {/g' prisma/schema.prisma
sed -i 's/modelName     String/doctorName    String/g' prisma/schema.prisma
sed -i 's/carModels     CarModel\[\]/doctorProfiles DoctorProfile[]/g' prisma/schema.prisma
sed -i 's/\[voiceAgentId, modelName\]/[voiceAgentId, doctorName]/g' prisma/schema.prisma

# Update comments
sed -i 's/e\.g\. "SYROS", "NEW SELTOS"/e.g. "Dr. Seema Dhir", "Dr. Arpit Jain"/g' prisma/schema.prisma
sed -i 's/e\.g\. "UP510"/e.g. "ARTEMIS_GGN"/g' prisma/schema.prisma

echo ""
echo "======================================"
echo "✅ Updates Complete!"
echo "======================================"
echo ""
echo "Files updated:"
echo "  - prisma/seed.ts"
echo "  - prisma/schema.prisma"
echo ""
echo "Backups created:"
echo "  - prisma/seed.ts.backup"
echo "  - prisma/schema.prisma.backup"
echo ""
echo "Next steps:"
echo "  1. Review changes: git diff"
echo "  2. Create migration: npx prisma migrate dev --name healthcare_terminology"
echo "  3. Apply changes: npx prisma migrate deploy"
echo ""
