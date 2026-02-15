import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { z } from "zod";

const updateMaternitySchemeSchema = z.object({
    schemeName: z.string().min(1).max(100).optional(),
    benefit: z.string().max(2000).nullish(),
    eligibility: z.string().max(2000).nullish(),
    documentation: z.string().max(2000).nullish(),
    enrolmentSteps: z.string().max(2000).nullish(),
    displayOrder: z.number().int().min(0).optional(),
    isActive: z.boolean().optional(),
});

/**
 * PATCH /api/voiceagents/[id]/maternity-schemes/[schemeId]
 * Update an existing maternity scheme
 */
export async function PATCH(
    req: NextRequest,
    { params }: { params: { id: string; schemeId: string } }
) {
    try {
        const body = await req.json();
        const data = updateMaternitySchemeSchema.parse(body);

        const updateData: Record<string, unknown> = {};
        if (data.schemeName !== undefined) updateData.schemeName = data.schemeName.trim();
        if (data.benefit !== undefined) updateData.benefit = data.benefit || null;
        if (data.eligibility !== undefined) updateData.eligibility = data.eligibility || null;
        if (data.documentation !== undefined) updateData.documentation = data.documentation || null;
        if (data.enrolmentSteps !== undefined) updateData.enrolmentSteps = data.enrolmentSteps || null;
        if (data.displayOrder !== undefined) updateData.displayOrder = data.displayOrder;
        if (data.isActive !== undefined) updateData.isActive = data.isActive;

        const scheme = await prisma.maternityScheme.update({
            where: {
                id: params.schemeId,
                voiceAgentId: params.id,
            },
            data: updateData,
        });

        return NextResponse.json(scheme);
    } catch (err: unknown) {
        if (
            err &&
            typeof err === "object" &&
            "code" in err &&
            (err as { code: string }).code === "P2002"
        ) {
            return NextResponse.json(
                { error: "This scheme name already exists for this voice agent" },
                { status: 409 }
            );
        }
        const message = err instanceof Error ? err.message : "Invalid request";
        return NextResponse.json({ error: message }, { status: 400 });
    }
}

/**
 * DELETE /api/voiceagents/[id]/maternity-schemes/[schemeId]
 * Delete a maternity scheme
 */
export async function DELETE(
    req: NextRequest,
    { params }: { params: { id: string; schemeId: string } }
) {
    try {
        await prisma.maternityScheme.delete({
            where: {
                id: params.schemeId,
                voiceAgentId: params.id,
            },
        });
        return NextResponse.json({ success: true });
    } catch (error) {
        console.error("Error deleting maternity scheme:", error);
        return NextResponse.json(
            { error: "Failed to delete scheme" },
            { status: 500 }
        );
    }
}
