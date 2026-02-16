import { PrismaClient } from '@prisma/client'
const prisma = new PrismaClient()

async function main() {
    // Get all agents
    const agents = await prisma.voiceAgent.findMany({
        select: {
            id: true,
            name: true,
            slug: true,
            vmnMappings: {
                select: {
                    vmn: true,
                    hospitalCode: true,
                },
                orderBy: { effectiveFrom: 'desc' }
            }
        }
    })
    
    console.log("\n=== VMN Mappings in Database ===\n")
    for (const agent of agents) {
        console.log(`Agent: ${agent.name} (${agent.slug})`)
        if (agent.vmnMappings.length === 0) {
            console.log("  No VMN mappings")
        } else {
            for (const mapping of agent.vmnMappings) {
                console.log(`  VMN: ${mapping.vmn} → Hospital Code: ${mapping.hospitalCode}`)
            }
        }
        console.log()
    }
    
    // Check specific VMNs
    console.log("\n=== Checking specific VMNs ===\n")
    const test_vmns = ["07941057770", "07948222444", "+917941057770", "+917948222444", "917941057770", "917948222444"]
    for (const vmn of test_vmns) {
        const mappings = await prisma.vmnMapping.findMany({
            where: { vmn: vmn },
            include: {
                voiceAgent: {
                    select: { slug: true, name: true }
                }
            }
        })
        if (mappings.length > 0) {
            console.log(`VMN "${vmn}" found:`)
            for (const m of mappings) {
                console.log(`  → Agent: ${m.voiceAgent.slug} (${m.voiceAgent.name}), Hospital Code: ${m.hospitalCode}`)
            }
        } else {
            console.log(`VMN "${vmn}" NOT found in database`)
        }
    }
}

main().catch(console.error).finally(() => prisma.$disconnect())
