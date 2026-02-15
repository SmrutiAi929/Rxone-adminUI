import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { z } from "zod";

const createDoctorSchema = z.object({
  doctorName: z.string().min(1, "Doctor name is required").max(200),
  pronunciation: z.string().max(100).nullish(),
  phonetic: z.string().max(100).nullish(),
  vehicleType: z.string().max(100).nullish(),
  keyFeatures: z.string().max(2000).nullish(),
  displayOrder: z.number().int().min(0).default(0),
  isActive: z.boolean().default(true),
});

/**
 * GET /api/voiceagents/[id]/doctor-profiles
 * List all doctor profiles for this voice agent
 */
export async function GET(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  try {
    const models = await prisma.doctorProfile.findMany({
      where: { voiceAgentId: params.id },
      orderBy: { displayOrder: "asc" },
    });
    return NextResponse.json(models);
  } catch (error) {
    console.error("Error fetching doctors:", error);
    return NextResponse.json(
      { error: "Failed to fetch doctors" },
      { status: 500 }
    );
  }
}

/**
 * POST /api/voiceagents/[id]/doctor-profiles
 * Create a new doctor profile
 */
export async function POST(
  req: NextRequest,
  { params }: { params: { id: string } }
) {
  try {
    const body = await req.json();
    const data = createDoctorSchema.parse(body);

    const model = await prisma.doctorProfile.create({
      data: {
        voiceAgentId: params.id,
        doctorName: data.doctorName.trim(),
        pronunciation: data.pronunciation || null,
        phonetic: data.phonetic || null,
        vehicleType: data.vehicleType || null,
        keyFeatures: data.keyFeatures || null,
        displayOrder: data.displayOrder,
        isActive: data.isActive,
      },
    });

    return NextResponse.json(model, { status: 201 });
  } catch (err: unknown) {
    // Handle unique constraint violation (duplicate model name for this agent)
    if (
      err &&
      typeof err === "object" &&
      "code" in err &&
      (err as { code: string }).code === "P2002"
    ) {
      return NextResponse.json(
        { error: "This doctor already exists for this voice agent" },
        { status: 409 }
      );
    }

    const message = err instanceof Error ? err.message : "Invalid request";
    return NextResponse.json({ error: message }, { status: 400 });
  }
}
