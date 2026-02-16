import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/src/lib/prisma";

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id: callSessionId } = await params;
    const body = await request.json();
    const { labels, labeledBy } = body;

    if (!labels || !Array.isArray(labels) || labels.length === 0) {
      return NextResponse.json({ error: "Missing or invalid labels array" }, { status: 400 });
    }
    if (!labeledBy) {
      return NextResponse.json({ error: "Missing labeledBy field" }, { status: 400 });
    }

    const callSession = await prisma.callSession.findUnique({
      where: { id: callSessionId },
      select: { id: true, voiceAgentId: true },
    });
    if (!callSession) {
      return NextResponse.json({ error: "Call session not found" }, { status: 404 });
    }

    const createdLabels = await Promise.all(
      labels.map((label: Record<string, unknown>) =>
        prisma.dataLabel.create({
          data: {
            callSessionId,
            voiceAgentId: callSession.voiceAgentId,
            fieldName: (label.fieldName as string) ?? "",
            fieldLabel: (label.fieldLabel as string) ?? null,
            originalValue: (label.originalValue as string) ?? null,
            correctedValue: (label.correctedValue as string) ?? "",
            correctionReason: (label.correctionReason as string) ?? null,
            audioSnippet: (label.audioSnippet as string) ?? null,
            userUtterance: (label.userUtterance as string) ?? null,
            isCorrect: label.isCorrect === true,
            attemptNumber: (label.attemptNumber as number) ?? null,
            labeledBy: labeledBy as string,
            notes: (label.notes as string) ?? null,
          },
        })
      )
    );

    await prisma.callSession.update({
      where: { id: callSessionId },
      data: {
        reviewStatus: "REVIEWED",
        reviewedAt: new Date(),
        reviewedBy: labeledBy as string,
      },
    });

    return NextResponse.json({
      success: true,
      labels: createdLabels,
      message: `Successfully created ${createdLabels.length} label(s)`,
    });
  } catch (error) {
    console.error("[Labels API] Error creating labels:", error);
    return NextResponse.json({ error: "Failed to create labels" }, { status: 500 });
  }
}

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  try {
    const { id: callSessionId } = await params;
    const labels = await prisma.dataLabel.findMany({
      where: { callSessionId },
      include: { voiceAgent: { select: { id: true, name: true, slug: true } } },
      orderBy: { labeledAt: "desc" },
    });
    return NextResponse.json({ success: true, labels });
  } catch (error) {
    console.error("[Labels API] Error fetching labels:", error);
    return NextResponse.json({ error: "Failed to fetch labels" }, { status: 500 });
  }
}
