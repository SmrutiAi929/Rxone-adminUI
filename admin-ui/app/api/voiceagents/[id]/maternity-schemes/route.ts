import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { z } from "zod";

const createMaternitySchemeSchema = z.object({
    schemeName: z.string().min(1, "Scheme name is required").max(100),
    benefit: z.string().max(2000).nullish(),
    eligibility: z.string().max(2000).nullish(),
    documentation: z.string().max(2000).nullish(),
    enrolmentSteps: z.string().max(2000).nullish(),
    displayOrder: z.number().int().min(0).default(0),
    isActive: z.boolean().default(true),
});

/**
 * GET /api/voiceagents/[id]/maternity-schemes
 * List all maternity schemes for a voice agent
 */
export async function GET(
    req: NextRequest,
    { params }: { params: { id: string } }
) {
    try {
        const schemes = await prisma.maternityScheme.findMany({
            where: { voiceAgentId: params.id },
            orderBy: { displayOrder: "asc" },
        });
        return NextResponse.json(schemes);
    } catch (error) {
        console.error("Error fetching maternity schemes:", error);
        return NextResponse.json(
            { error: "Failed to fetch schemes" },
            { status: 500 }
        );
    }
}

/**
 * POST /api/voiceagents/[id]/maternity-schemes
 * Create a new maternity scheme
 */
export async function POST(
    req: NextRequest,
    { params }: { params: { id: string } }
) {
    try {
        const body = await req.json();
        const data = createMaternitySchemeSchema.parse(body);

        const scheme = await prisma.maternityScheme.create({
            data: {
                voiceAgentId: params.id,
                schemeName: data.schemeName.trim(),
                benefit: data.benefit || null,
                eligibility: data.eligibility || null,
                documentation: data.documentation || null,
                enrolmentSteps: data.enrolmentSteps || null,
                displayOrder: data.displayOrder,
                isActive: data.isActive,
            },
        });

        return NextResponse.json(scheme, { status: 201 });
    } catch (err: unknown) {
        if (
            err &&
            typeof err === "object" &&
            "code" in err &&
            (err as { code: string }).code === "P2002"
        ) {
            return NextResponse.json(
                { error: "This scheme already exists for this voice agent" },
                { status: 409 }
            );
        }

        const message = err instanceof Error ? err.message : "Invalid request";
        return NextResponse.json({ error: message }, { status: 400 });
    }
}
