import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";

/**
 * Public API endpoint for telephony service to fetch system instructions by agent slug.
 *
 * GET /api/telephony/prompt/giva
 * GET /api/telephony/prompt/gsdm
 * GET /api/telephony/prompt/artemis-demo
 * GET /api/telephony/prompt/spotlight
 *
 * Returns: { systemInstructions: string, voiceName: string, greeting: string, ... }
 *
 * This endpoint is called by the Python telephony service when a new call connects.
 * It does NOT require authentication (telephony service runs on same VM).
 */
export async function GET(
  req: NextRequest,
  { params }: { params: { slug: string } }
) {
  try {
    const agent = await prisma.voiceAgent.findUnique({
      where: { slug: params.slug },
      select: {
        id: true,
        name: true,
        slug: true,
        greeting: true,
        accent: true,
        language: true,
        voiceName: true,
        systemInstructions: true,
        isActive: true,
        guardrails: {
          where: { enabled: true },
          select: { name: true, ruleText: true },
          orderBy: { createdAt: "asc" },
        },
        doctorProfiles: {
          where: { isActive: true },
          select: {
            doctorName: true,
            pronunciation: true,
            phonetic: true,
            department: true,
            fee: true,
            timing: true,
            panelTiming: true,
            coordinatorName: true,
            coordinatorContact: true,
            keyFeatures: true,
          },
          orderBy: { displayOrder: "asc" },
        },
        maternitySchemes: {
          where: { isActive: true },
          select: {
            schemeName: true,
            benefit: true,
            eligibility: true,
            documentation: true,
            enrolmentSteps: true,
          },
          orderBy: { displayOrder: "asc" },
        },
        skillPrograms: {
          where: { isActive: true },
          select: {
            programName: true,
            shortName: true,
            description: true,
            benefits: true,
            eligibility: true,
            howToApply: true,
          },
          orderBy: { displayOrder: "asc" },
        },
        siPayloadTemplate: true,
        waybeoPayloadTemplate: true,
        siCustomerName: true,
        siEndpointUrl: true,
        siAuthHeader: true,
        waybeoEndpointUrl: true,
        waybeoAuthHeader: true,
        rxoneUserId: true,
        rxoneAgentId: true,
        vmnMappings: {
          select: { vmn: true, hospitalCode: true, effectiveFrom: true },
          orderBy: { effectiveFrom: "desc" as const },
        },
      },
    });

    if (!agent) {
      return NextResponse.json(
        { error: `Agent not found: ${params.slug}` },
        { status: 404 }
      );
    }

    if (!agent.isActive) {
      return NextResponse.json(
        { error: `Agent is inactive: ${params.slug}` },
        { status: 403 }
      );
    }

    const voiceNameMap: Record<string, string> = {
      ANANYA: "Aoede",
      PRIYA: "Puck",
      CHITRA: "Charon",
      KAVYA: "Kore",
      FARHAN: "Fenrir",
      SHIMMER: "shimmer",
    };

    let fullInstructions = agent.systemInstructions || "";

    const today = new Date().toLocaleDateString("en-IN", {
      day: "numeric",
      month: "long",
      year: "numeric",
      timeZone: "Asia/Kolkata",
    });
    fullInstructions = `[Current Date: ${today}. Use this date for all time references. Current year is ${new Date().getFullYear()}.]\n\n` + fullInstructions;

    // Inject doctor profiles (e.g. Artemis Demo)
    if (agent.doctorProfiles && agent.doctorProfiles.length > 0) {
      const doctorNames = agent.doctorProfiles.map((d) => d.doctorName).join(", ");
      const pronunciationLines = agent.doctorProfiles
        .filter((d) => d.pronunciation)
        .map((d) => `- ${d.doctorName}: pronounce as "${d.pronunciation}"${d.phonetic ? ` ${d.phonetic}` : ""}`)
        .join("\n");

      let doctorSection = `\n\n--- DOCTOR PROFILES ---`;
      doctorSection += `\nYou MUST use these exact doctor names when referring to doctors.`;
      doctorSection += `\nDoctors: ${doctorNames}`;
      if (pronunciationLines) {
        doctorSection += `\n\nPronunciation Guide:\n${pronunciationLines}`;
      }
      doctorSection += `\n\nDetails (use when caller asks about a doctor):`;
      for (const d of agent.doctorProfiles) {
        const timingStr = d.timing != null ? (typeof d.timing === "string" ? d.timing : JSON.stringify(d.timing)) : (d.panelTiming || "—");
        doctorSection += `\n\n${d.doctorName}`;
        if (d.department) doctorSection += ` | Department: ${d.department}`;
        if (d.fee) doctorSection += ` | Fee: ${d.fee}`;
        doctorSection += ` | Timing: ${timingStr}`;
        if (d.panelTiming) doctorSection += ` | Panel: ${d.panelTiming}`;
        if (d.coordinatorName) doctorSection += ` | Coordinator: ${d.coordinatorName}`;
        if (d.keyFeatures) doctorSection += `\n  ${d.keyFeatures}`;
      }
      doctorSection += `\n--- END DOCTOR PROFILES ---`;
      fullInstructions += doctorSection;
    }

    // Inject maternity schemes (e.g. GIVA)
    if (agent.maternitySchemes && agent.maternitySchemes.length > 0) {
      let schemeSection = `\n\n--- MATERNITY SCHEMES ---`;
      for (const s of agent.maternitySchemes) {
        schemeSection += `\n\n${s.schemeName}`;
        if (s.benefit) schemeSection += `\nBenefit: ${s.benefit}`;
        if (s.eligibility) schemeSection += `\nEligibility: ${s.eligibility}`;
        if (s.documentation) schemeSection += `\nDocumentation: ${s.documentation}`;
        if (s.enrolmentSteps) schemeSection += `\nEnrolment: ${s.enrolmentSteps}`;
      }
      schemeSection += `\n--- END MATERNITY SCHEMES ---`;
      fullInstructions += schemeSection;
    }

    // Inject skill programs (e.g. GSDM)
    if (agent.skillPrograms && agent.skillPrograms.length > 0) {
      let programSection = `\n\n--- SKILL PROGRAMS ---`;
      for (const p of agent.skillPrograms) {
        programSection += `\n\n${p.programName}${p.shortName ? ` (${p.shortName})` : ""}`;
        if (p.description) programSection += `\nDescription: ${p.description}`;
        if (p.benefits) programSection += `\nBenefits: ${p.benefits}`;
        if (p.eligibility) programSection += `\nEligibility: ${p.eligibility}`;
        if (p.howToApply) programSection += `\nHow to apply: ${p.howToApply}`;
      }
      programSection += `\n--- END SKILL PROGRAMS ---`;
      fullInstructions += programSection;
    }

    if (agent.guardrails && agent.guardrails.length > 0) {
      const guardrailRules = agent.guardrails
        .map((g, i) => `${i + 1}. ${g.name}: ${g.ruleText}`)
        .join("\n");
      fullInstructions += `\n\n--- MANDATORY GUARDRAILS ---\nYou MUST follow these guardrails strictly at all times:\n${guardrailRules}\n--- END GUARDRAILS ---`;
    }

    return NextResponse.json({
      id: agent.id,
      name: agent.name,
      slug: agent.slug,
      greeting: agent.greeting,
      accent: agent.accent,
      language: agent.language,
      voiceName: agent.voiceName,
      geminiVoice: voiceNameMap[agent.voiceName] || "Aoede",
      systemInstructions: fullInstructions,
      siPayloadTemplate: agent.siPayloadTemplate,
      waybeoPayloadTemplate: agent.waybeoPayloadTemplate,
      siCustomerName: agent.siCustomerName || null,
      siEndpointUrl: agent.siEndpointUrl || null,
      siAuthHeader: agent.siAuthHeader || null,
      waybeoEndpointUrl: agent.waybeoEndpointUrl || null,
      waybeoAuthHeader: agent.waybeoAuthHeader || null,
      rxoneUserId: agent.rxoneUserId || null,
      rxoneAgentId: agent.rxoneAgentId || null,
      vmnMappings: (agent.vmnMappings || []).reduce(
        (acc: Record<string, string>, m: { vmn: string; hospitalCode: string }) => {
          acc[m.vmn] = m.hospitalCode;
          return acc;
        },
        {} as Record<string, string>
      ),
    });
  } catch (error) {
    console.error("Error fetching agent prompt:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
