import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { z } from "zod";

const updateSkillProgramSchema = z.object({
  programName: z.string().min(1).max(200).optional(),
  shortName: z.string().max(50).nullish(),
  description: z.string().max(5000).nullish(),
  benefits: z.string().max(2000).nullish(),
  eligibility: z.string().max(2000).nullish(),
  howToApply: z.string().max(2000).nullish(),
  displayOrder: z.number().int().min(0).optional(),
  isActive: z.boolean().optional(),
});

/**
 * PATCH /api/voiceagents/[id]/skill-programs/[programId]
 * Update an existing skill program
 */
export async function PATCH(
  req: NextRequest,
  { params }: { params: { id: string; programId: string } }
) {
  try {
    const body = await req.json();
    const data = updateSkillProgramSchema.parse(body);

    const updateData: Record<string, unknown> = {};
    if (data.programName !== undefined) updateData.programName = data.programName.trim();
    if (data.shortName !== undefined) updateData.shortName = data.shortName || null;
    if (data.description !== undefined) updateData.description = data.description || null;
    if (data.benefits !== undefined) updateData.benefits = data.benefits || null;
    if (data.eligibility !== undefined) updateData.eligibility = data.eligibility || null;
    if (data.howToApply !== undefined) updateData.howToApply = data.howToApply || null;
    if (data.displayOrder !== undefined) updateData.displayOrder = data.displayOrder;
    if (data.isActive !== undefined) updateData.isActive = data.isActive;

    const program = await prisma.skillProgram.update({
      where: {
        id: params.programId,
        voiceAgentId: params.id,
      },
      data: updateData,
    });

    return NextResponse.json(program);
  } catch (err: unknown) {
    if (
      err &&
      typeof err === "object" &&
      "code" in err &&
      (err as { code: string }).code === "P2002"
    ) {
      return NextResponse.json(
        { error: "This program name already exists for this voice agent" },
        { status: 409 }
      );
    }
    const message = err instanceof Error ? err.message : "Invalid request";
    return NextResponse.json({ error: message }, { status: 400 });
  }
}

/**
 * DELETE /api/voiceagents/[id]/skill-programs/[programId]
 * Delete a skill program
 */
export async function DELETE(
  req: NextRequest,
  { params }: { params: { id: string; programId: string } }
) {
  try {
    await prisma.skillProgram.delete({
      where: {
        id: params.programId,
        voiceAgentId: params.id,
      },
    });
    return NextResponse.json({ success: true });
  } catch (error) {
    console.error("Error deleting skill program:", error);
    return NextResponse.json(
      { error: "Failed to delete skill program" },
      { status: 500 }
    );
  }
}
