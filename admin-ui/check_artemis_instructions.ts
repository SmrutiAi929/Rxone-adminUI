/**
 * Verify Artemis and Artemis Demo have the same updated instructions from artemis_demo_prompt.txt.
 * Run from admin-ui: npx tsx check_artemis_instructions.ts
 */
import { PrismaClient } from "@prisma/client";

const prisma = new PrismaClient();

// Unique strings from our recent prompt updates (if present, instructions are updated)
const UPDATED_MARKERS = [
  "VERIFICATION/CONFIRMATION — maintain same language",
  "one breath with NO pause",
  "Do NOT switch to Hindi at verification",
];

async function main() {
  const artemis = await prisma.voiceAgent.findUnique({
    where: { slug: "artemis" },
    select: { id: true, name: true, slug: true, systemInstructions: true },
  });
  const artemisDemo = await prisma.voiceAgent.findUnique({
    where: { slug: "artemis-demo" },
    select: { id: true, name: true, slug: true, systemInstructions: true },
  });

  if (!artemis || !artemisDemo) {
    console.log("Missing agent(s):", { artemis: !!artemis, artemisDemo: !!artemisDemo });
    return;
  }

  const lenA = (artemis.systemInstructions || "").length;
  const lenD = (artemisDemo.systemInstructions || "").length;
  const instrA = artemis.systemInstructions || "";
  const instrD = artemisDemo.systemInstructions || "";

  console.log("--- Artemis (artemis) ---");
  console.log("  Instructions length:", lenA);
  console.log("--- Artemis Demo (artemis-demo) ---");
  console.log("  Instructions length:", lenD);
  console.log("  Same length?", lenA === lenD ? "Yes" : "No");
  console.log("  Identical content?", instrA === instrD ? "Yes" : "No");

  console.log("\n--- Update markers (present in instructions?) ---");
  for (const marker of UPDATED_MARKERS) {
    const inArtemis = instrA.includes(marker);
    const inDemo = instrD.includes(marker);
    console.log(`  "${marker.slice(0, 50)}..." → Artemis: ${inArtemis}, Artemis Demo: ${inDemo}`);
  }

  if (instrA === instrD && lenA > 1000) {
    console.log("\n✅ Artemis and Artemis Demo have the same instructions and look fully populated.");
  } else if (instrA !== instrD) {
    console.log("\n⚠️ Instructions differ between Artemis and Artemis Demo. Re-run: npm run prisma:seed");
  } else {
    console.log("\n⚠️ Instructions may be short or fallback. Check seed read path for artemis_demo_prompt.txt.");
  }
}

main()
  .catch(console.error)
  .finally(() => prisma.$disconnect());
