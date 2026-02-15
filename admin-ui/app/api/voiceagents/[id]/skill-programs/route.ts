import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { z } from "zod";

const createSkillProgramSchema = z.object({
  programName: z.string().min(1, "Program name is required").max(200),
  shortName: z.string().max(50).nullish(),
  description: z.string().max(5000).nullish(),
  benefits: z.string().max(2000).nullish(),
  eligibility: z.string().max(2000).nullish(),
  howToApply: z.string().max(2000).nullish(),
  displayOrder: z.number().int().min(0).default(0),
  isActive: z.boolean().default(true),
});

/**
 * GET /api/voiceagents/[id]/skill-programs
 * List all skill programs for a voice agent
 */
export async function GET(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  try {
    const programs = await prisma.skillProgram.findMany({
      where: { voiceAgentId: params.id },
      orderBy: { displayOrder: "asc" },
    });
    return NextResponse.json(programs);
  } catch (error) {
    console.error("Error fetching skill programs:", error);
    return NextResponse.json(
      { error: "Failed to fetch skill programs" },
      { status: 500 }
    );
  }
}

/**
 * POST /api/voiceagents/[id]/skill-programs
 * Create a new skill program
 */
export async function POST(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  try {
    const body = await req.json();
    const data = createSkillProgramSchema.parse(body);

    const program = await prisma.skillProgram.create({
      data: {
        voiceAgentId: params.id,
        programName: data.programName.trim(),
        shortName: data.shortName?.trim() || null,
        description: data.description || null,
        benefits: data.benefits || null,
        eligibility: data.eligibility || null,
        howToApply: data.howToApply || null,
        displayOrder: data.displayOrder,
        isActive: data.isActive,
      },
    });

    return NextResponse.json(program, { status: 201 });
  } catch (err: unknown) {
    if (
      err &&
      typeof err === "object" &&
      "code" in err &&
      (err as { code: string }).code === "P2002"
    ) {
      return NextResponse.json(
        { error: "This program already exists for this voice agent" },
        { status: 409 }
      );
    }
    const message = err instanceof Error ? err.message : "Invalid request";
    return NextResponse.json({ error: message }, { status: 400 });
  }
}
