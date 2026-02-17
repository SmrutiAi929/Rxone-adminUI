import { NextRequest, NextResponse } from "next/server";
import { ReviewStatus } from "@prisma/client";
import { prisma } from "@/src/lib/prisma";

const REVIEW_STATUS_VALUES: ReviewStatus[] = ["PENDING", "IN_REVIEW", "REVIEWED", "NO_ISSUES"];

export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams;
    const voiceAgentId = searchParams.get("voiceAgentId") || undefined;
    const statusParam = searchParams.get("status");
    const status = REVIEW_STATUS_VALUES.includes(statusParam as ReviewStatus)
      ? (statusParam as ReviewStatus)
      : undefined;
    const page = parseInt(searchParams.get("page") || "1");
    const limit = parseInt(searchParams.get("limit") || "20");
    const skip = (page - 1) * limit;

    const where = {
      ...(voiceAgentId && { voiceAgentId }),
      reviewStatus: status
        ? { in: [status] as ReviewStatus[] }
        : { in: ["PENDING", "IN_REVIEW"] as ReviewStatus[] },
    };

    const [calls, totalCount] = await Promise.all([
      prisma.callSession.findMany({
        where,
        include: {
          voiceAgent: { select: { id: true, name: true, slug: true } },
          dataLabels: true,
        },
        orderBy: [{ reviewStatus: "asc" }, { startedAt: "desc" }],
        skip,
        take: limit,
      }),
      prisma.callSession.count({ where }),
    ]);

    const callsWithMetrics = calls.map((call) => {
      const payloadJson = call.payloadJson as Record<string, unknown> | null;
      const responseData = (payloadJson?.response_data as Record<string, unknown>[] | undefined) || [];
      const fields = responseData.map((item: Record<string, unknown>) => {
        const keyResponse = (item.key_response as string) ?? "";
        const attempts = (item.attempts as number) ?? 1;
        const remarks = (item.remarks as string) ?? null;
        const needsReview: boolean =
          !keyResponse?.trim() || attempts > 1 || !!(remarks && remarks !== "verified");
        return {
          fieldName: item.key_value,
          fieldLabel: item.key_label,
          value: keyResponse,
          attempts,
          attemptsDetails: item.attempts_details ?? null,
          remarks,
          needsReview,
        };
      });
      const fieldsNeedingReview = fields.filter((f) => f.needsReview).length;
      const totalFields = fields.length;
      const dataQualityScore =
        totalFields > 0 ? Math.round(((totalFields - fieldsNeedingReview) / totalFields) * 100) : 0;
      return {
        id: call.id,
        callId: call.callId,
        voiceAgent: call.voiceAgent,
        startedAt: call.startedAt,
        endedAt: call.endedAt,
        durationSec: call.durationSec,
        outcome: call.outcome,
        sentiment: call.sentiment,
        reviewStatus: call.reviewStatus,
        reviewedAt: call.reviewedAt,
        reviewedBy: call.reviewedBy,
        extractedFields: fields,
        fieldsNeedingReview,
        totalFields,
        dataQualityScore,
        existingLabels: call.dataLabels.length,
      };
    });

    return NextResponse.json({
      success: true,
      calls: callsWithMetrics,
      pagination: { page, limit, totalCount, totalPages: Math.ceil(totalCount / limit) },
    });
  } catch (error) {
    console.error("[Review API] Error fetching calls:", error);
    return NextResponse.json({ error: "Failed to fetch calls for review" }, { status: 500 });
  }
}

export async function PATCH(request: NextRequest) {
  try {
    const body = await request.json();
    const { callSessionId, reviewStatus, reviewedBy } = body;
    if (!callSessionId || !reviewStatus) {
      return NextResponse.json(
        { error: "Missing required fields: callSessionId, reviewStatus" },
        { status: 400 }
      );
    }
    const updated = await prisma.callSession.update({
      where: { id: callSessionId },
      data: {
        reviewStatus,
        reviewedAt: reviewStatus === "REVIEWED" ? new Date() : null,
        reviewedBy: reviewStatus === "REVIEWED" ? reviewedBy : null,
      },
      include: { voiceAgent: { select: { id: true, name: true, slug: true } } },
    });
    return NextResponse.json({ success: true, callSession: updated });
  } catch (error) {
    console.error("[Review API] Error updating review status:", error);
    return NextResponse.json({ error: "Failed to update review status" }, { status: 500 });
  }
}
