import { PrismaClient } from '@prisma/client';

const prisma = new PrismaClient();

async function main() {
    const schemes = await prisma.maternityScheme.findMany({
        orderBy: { displayOrder: 'asc' },
        select: {
            id: true,
            schemeName: true,
            benefit: true,
            eligibility: true,
            documentation: true,
            enrolmentSteps: true,
            isActive: true,
        }
    });

    console.log(JSON.stringify(schemes, null, 2));
}

main()
    .catch(e => {
        console.error(e);
        process.exit(1);
    })
    .finally(async () => {
        await prisma.$disconnect();
    });
