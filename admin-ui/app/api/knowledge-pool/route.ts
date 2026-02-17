import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/src/lib/prisma";

export const dynamic = "force-dynamic";

/**
 * GET /api/knowledge-pool
 * Fetches human-labeled corrections for telephony to augment prompts.
 * Query: voiceAgentSlug?, fieldName?, limit?, onlyCorrections?
 */
export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams;
    const voiceAgentSlug = searchParams.get("voiceAgentSlug") || undefined;
    const fieldName = searchParams.get("fieldName") || undefined;
    const limit = Math.min(parseInt(searchParams.get("limit") || "100", 10) || 100, 500);
    const onlyCorrections = searchParams.get("onlyCorrections") !== "false";

    const where: { isCorrect?: boolean; fieldName?: string; voiceAgent?: { slug: string } } = {};
    if (onlyCorrections) where.isCorrect = false;
    if (fieldName) where.fieldName = fieldName;
    if (voiceAgentSlug) where.voiceAgent = { slug: voiceAgentSlug };

    const labels = await prisma.dataLabel.findMany({
      where,
      include: {
        voiceAgent: { select: { id: true, slug: true, name: true } },
        callSession: { select: { id: true, callId: true, startedAt: true } },
      },
      orderBy: { labeledAt: "desc" },
      take: limit,
    });

    const knowledgePool = labels.map((label) => ({
      id: label.id,
      voiceAgent: label.voiceAgent?.slug,
      fieldName: label.fieldName,
      fieldLabel: label.fieldLabel,
      originalValue: label.originalValue,
      correctedValue: label.correctedValue,
      correctionReason: label.correctionReason,
      audioSnippet: label.audioSnippet,
      userUtterance: label.userUtterance,
      labeledAt: label.labeledAt,
      callId: label.callSession?.callId,
    }));

    const groupedByField: Record<string, typeof knowledgePool> = {};
    knowledgePool.forEach((item) => {
      if (!groupedByField[item.fieldName]) groupedByField[item.fieldName] = [];
      groupedByField[item.fieldName].push(item);
    });

    return NextResponse.json({
      success: true,
      knowledgePool,
      groupedByField,
      totalCount: labels.length,
      metadata: { voiceAgentSlug, fieldName, onlyCorrections },
    });
  } catch (error) {
    console.error("[Knowledge Pool API] Error:", error);
    return NextResponse.json(
      { error: "Failed to fetch knowledge pool" },
      { status: 500 }
    );
  }
}
