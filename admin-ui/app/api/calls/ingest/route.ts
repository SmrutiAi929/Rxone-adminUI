import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { Prisma } from "@prisma/client";

/**
 * POST /api/calls/ingest
 * 
 * Receives and stores the RxOne / SI webhook payload format.
 * This endpoint should be called by the webhook service after generating
 * the payload, so the data is available in the admin UI for analytics.
 * 
 * Expected payload format (RxOne / SI Webhook format):
 * {
 *   "id": "bot_...",
 *   "call_ref_id": "...",
 *   "customer_name": "Kia",
 *   "store_code": "UK401",
 *   "customer_number": 919556091099,
 *   "start_time": "2026-01-31 13:36:41",
 *   "end_time": "2026-01-31 13:38:00",
 *   "duration": 79,
 *   "completion_status": "partial",
 *   "response_data": [
 *     { "key_value": "name", "key_response": "Suman", ... },
 *     { "key_value": "model", "key_response": "EV9", ... },
 *     { "key_value": "test_drive", "key_response": "No", ... }
 *   ],
 *   "transcript": [
 *     { "timestamp": "...", "speaker": "user", "text": "..." },
 *     { "timestamp": "...", "speaker": "agent", "text": "..." }
 *   ],
 *   ...
 * }
 */

interface ResponseDataItem {
  key_value: string;
  key_response: string;
  key_label?: string;
  remarks?: string;
  attempts?: number;
}

interface TranscriptEntry {
  timestamp: string;
  speaker: string;
  text: string;
}

interface CallControlEvent {
  type: "hangup" | "transfer";
  reason?: string;
  timestamp: string;
  status?: string;
}

interface SIPayload {
  id?: string;
  call_ref_id: string;
  agent_slug?: string;
  customer_name?: string;
  call_vendor?: string;
  store_code?: string;
  customer_number?: number | string;
  start_time?: string;
  end_time?: string;
  duration?: number;
  completion_status?: string;
  response_data?: ResponseDataItem[];
  transcript?: TranscriptEntry[];
  language?: {
    welcome?: string;
    conversational?: string;
  };
  dealer_routing?: {
    status?: boolean;
    reason?: string;
    time?: string;
  };
  dropoff?: {
    time?: string;
    action?: string;
  };
  // Exotel payload and call control event (new in v0.6)
  waybeo_payload?: Record<string, unknown>;
  call_control_event?: CallControlEvent;
  // Webhook responses (new in v0.7)
  si_webhook_response?: {
    success: boolean;
    status_code: number;
    response_body: string;
  };
  waybeo_webhook_response?: {
    success: boolean;
    status_code: number;
    response_body: string;
  };
  // Pre-generated summary and sentiment from telephony service (new in v0.8)
  summary?: string;
  sentiment?: "POSITIVE" | "NEUTRAL" | "NEGATIVE";
  sentimentScore?: number;
  // Exotel/telephony headers received at call start (contains callid, caller number, store code)
  waybeo_headers?: Record<string, string>;
  // Appointment booking details for healthcare agents (RxOne)
  appointment_booking_details?: {
    patient_name?: string;
    caller_name?: string;
    doctor?: { title?: string; first_name?: string; middle_name?: string; last_name?: string } | string;
    doctor_name?: string;
    appointment_date?: string;
    appointment_time?: string;
    age?: number;
    gender?: string;
    [k: string]: unknown;
  };
}

// RxOne payload shape (telephony sends this to ingest; we normalize to internal IngestPayload shape)
interface RxOnePayload {
  call_sid: string;
  agent_id: string;
  user_id?: string;
  call_start_time?: string;
  call_end_time?: string;
  call_duration_seconds?: number;
  call_outcome?: string;
  phone?: string;
  caller_name?: string;
  transcript?: { summary?: string; segments?: Array<{ speaker: string; text: string; timestamp?: string }> };
  appointment_booking_details?: {
    patient_name?: string;
    caller_name?: string;
    doctor?: { title?: string; first_name?: string; middle_name?: string; last_name?: string } | string;
    doctor_name?: string;
    appointment_date?: string;
    appointment_time?: string;
    age?: number;
    gender?: string;
    [k: string]: unknown;
  };
  meta?: { language?: string; [k: string]: unknown };
  summary?: string;
  sentiment?: "POSITIVE" | "NEUTRAL" | "NEGATIVE";
  sentimentScore?: number;
  si_webhook_response?: { success: boolean; status_code: number; response_body: string };
  waybeo_webhook_response?: { success: boolean; status_code: number; response_body: string };
  [k: string]: unknown;
}

function isRxOnePayload(body: Record<string, unknown>): body is RxOnePayload {
  return typeof (body as RxOnePayload).call_sid === "string" && typeof (body as RxOnePayload).agent_id === "string";
}

/** Map a segment or conversation entry to TranscriptEntry */
function toTranscriptEntry(seg: { speaker?: string; text?: string; timestamp?: string }): TranscriptEntry {
  return {
    timestamp: seg.timestamp ?? "",
    speaker: seg.speaker ?? "user",
    text: seg.text ?? "",
  };
}

/** Map RxOne payload to internal ingest shape (same shape as SIPayload so one pipeline works). */
function normalizeRxOneToSI(body: RxOnePayload): SIPayload {
  // Telephony may send transcript as: array (raw conversation), { segments: [...] }, or JSON string
  let rawTranscript = body.transcript as
    | { summary?: string; segments?: Array<{ speaker?: string; text?: string; timestamp?: string }> }
    | Array<{ speaker?: string; text?: string; timestamp?: string }>
    | string
    | undefined;
  if (typeof rawTranscript === "string") {
    try {
      rawTranscript = JSON.parse(rawTranscript) as typeof rawTranscript;
    } catch {
      rawTranscript = undefined;
    }
  }
  const segments = Array.isArray(rawTranscript)
    ? rawTranscript
    : (rawTranscript && typeof rawTranscript === "object" ? (rawTranscript as { segments?: unknown[] }).segments : undefined);
  const segmentList = Array.isArray(segments) ? segments : [];
  const transcript: TranscriptEntry[] = segmentList.map((seg) =>
    toTranscriptEntry(seg as { speaker?: string; text?: string; timestamp?: string })
  );

  const callOutcome = (body.call_outcome ?? "").toLowerCase();
  let completion_status = "partial";
  if (callOutcome === "successful" || callOutcome === "complete") completion_status = "complete";
  else if (callOutcome === "abandoned" || callOutcome === "incomplete") completion_status = "incomplete";

  return {
    call_ref_id: body.call_sid,
    agent_slug: typeof (body as Record<string, unknown>).agent_slug === "string" ? (body as Record<string, unknown>).agent_slug as string : undefined,
    customer_name: body.caller_name ?? undefined,
    customer_number: body.phone ?? undefined,
    start_time: body.call_start_time ?? undefined,
    end_time: body.call_end_time ?? undefined,
    duration: body.call_duration_seconds ?? undefined,
    completion_status,
    response_data: [],
    transcript,
    summary: body.summary,
    sentiment: body.sentiment,
    sentimentScore: body.sentimentScore,
    si_webhook_response: body.si_webhook_response,
    // Preserve appointment_booking_details for healthcare agents
    appointment_booking_details: body.appointment_booking_details,
    waybeo_webhook_response: body.waybeo_webhook_response,
  };
}

// Helper to extract value from response_data array
function getResponseValue(responseData: ResponseDataItem[] | undefined, keyValue: string): string | null {
  if (!responseData) return null;
  const item = responseData.find((r) => r.key_value === keyValue);
  return item?.key_response?.trim() || null;
}

// Compute review status from response_data for Human Review tab
function computeReviewStatus(responseData?: ResponseDataItem[]): "PENDING" | "NO_ISSUES" {
  if (!responseData || responseData.length === 0) return "NO_ISSUES";
  let needingReview = 0;
  for (const item of responseData) {
    const val = (item.key_response ?? "").toString().trim();
    const attempts = (item.attempts as number) ?? 1;
    const remarks = (item.remarks as string) ?? "";
    if (!val || attempts > 1 || (remarks && remarks !== "verified")) needingReview++;
  }
  const ratio = needingReview / responseData.length;
  return ratio > 0.2 ? "PENDING" : "NO_ISSUES";
}

// Map completion_status to CallOutcome enum
function mapCompletionStatus(status?: string): "COMPLETE" | "PARTIAL" | "INCOMPLETE" | "TRANSFERRED" | null {
  if (!status) return null;
  const normalized = status.toLowerCase();
  if (normalized === "complete" || normalized === "completed") return "COMPLETE";
  if (normalized === "partial") return "PARTIAL";
  if (normalized === "incomplete") return "INCOMPLETE";
  if (normalized === "transferred" || normalized === "transfer") return "TRANSFERRED";
  return null;
}

// Generate summary and sentiment from transcript using Gemini 2.0 Flash
async function generateSummaryAndSentiment(transcript: TranscriptEntry[], callId: string): Promise<{
  summary: string | null;
  sentiment: "POSITIVE" | "NEUTRAL" | "NEGATIVE" | null;
  sentimentScore: number | null;
}> {
  const apiKey = process.env.GOOGLE_API_KEY || process.env.GEMINI_API_KEY;
  
  if (!apiKey) {
    console.error(`[Ingest] ${callId}: No GOOGLE_API_KEY or GEMINI_API_KEY found in environment`);
    return { summary: null, sentiment: null, sentimentScore: null };
  }
  
  if (!transcript || transcript.length === 0) {
    console.log(`[Ingest] ${callId}: No transcript entries to analyze`);
    return { summary: null, sentiment: null, sentimentScore: null };
  }

  try {
    // Format transcript for analysis
    const conversationText = transcript
      .map((entry) => `${entry.speaker.toUpperCase()}: ${entry.text}`)
      .join("\n");

    console.log(`[Ingest] ${callId}: Calling Gemini 2.0 Flash for summary (${transcript.length} entries)`);

    // Use Gemini 2.0 Flash API (consistent with telephony extraction)
    const response = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=${apiKey}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          contents: [
            {
              parts: [
                {
                  text: `Analyze the following voice agent call transcript.

Provide:
1. Overall sentiment (POSITIVE, NEUTRAL, or NEGATIVE) based on caller/customer satisfaction
2. Sentiment score from 0.0 to 1.0 (0.0 = very negative, 0.5 = neutral, 1.0 = very positive)
3. A concise 2-3 sentence summary of the call: what the caller wanted, what information was exchanged, and the outcome

TRANSCRIPT:
${conversationText}

Respond ONLY with valid JSON (no markdown, no backticks):
{
  "sentiment": "POSITIVE",
  "sentimentScore": 0.75,
  "summary": "Summary text here"
}`,
                },
              ],
            },
          ],
          generationConfig: {
            temperature: 0.2,
            maxOutputTokens: 500,
          },
        }),
      }
    );

    if (!response.ok) {
      const errorText = await response.text();
      console.error(`[Ingest] ${callId}: Gemini API error ${response.status}: ${errorText.slice(0, 200)}`);
      return { summary: null, sentiment: null, sentimentScore: null };
    }

    const data = await response.json();
    const responseText = data.candidates?.[0]?.content?.parts?.[0]?.text || "";

    // Parse JSON from response (handle markdown code blocks)
    let jsonStr = responseText;
    if (responseText.includes("```")) {
      const jsonMatch = responseText.match(/```(?:json)?\s*([\s\S]*?)\s*```/);
      jsonStr = jsonMatch ? jsonMatch[1] : responseText;
    }
    const jsonMatch = jsonStr.match(/\{[\s\S]*\}/);
    if (!jsonMatch) {
      console.error(`[Ingest] ${callId}: Could not parse JSON from Gemini response`);
      return { summary: null, sentiment: null, sentimentScore: null };
    }

    const analysis = JSON.parse(jsonMatch[0]);
    console.log(`[Ingest] ${callId}: Summary generated successfully - sentiment: ${analysis.sentiment}`);
    
    return {
      summary: analysis.summary || null,
      sentiment: analysis.sentiment || null,
      sentimentScore: analysis.sentimentScore ? parseFloat(analysis.sentimentScore) : null,
    };
  } catch (error) {
    console.error(`[Ingest] ${callId}: Error generating summary/sentiment:`, error);
    return { summary: null, sentiment: null, sentimentScore: null };
  }
}

export async function POST(request: NextRequest) {
  try {
    const body = (await request.json()) as Record<string, unknown>;

    // Accept either legacy SI (call_ref_id) or RxOne (call_sid + agent_id) payload
    let payload: SIPayload;
    let rxoneAgentId: string | undefined;
    if (isRxOnePayload(body)) {
      rxoneAgentId = body.agent_id;
      payload = normalizeRxOneToSI(body);
      const hasPregen = !!(payload.summary ?? payload.sentiment);
      console.log(`[Ingest] RxOne payload ${payload.call_ref_id}: transcript=${payload.transcript?.length ?? 0} entries, pre-generated summary=${hasPregen}`);
    } else {
      payload = body as unknown as SIPayload;
      if (!payload.call_ref_id) {
        return NextResponse.json(
          { error: "Missing required field: call_ref_id (or call_sid + agent_id for RxOne format)" },
          { status: 400 }
        );
      }
    }

    if (!payload.call_ref_id) {
      return NextResponse.json(
        { error: "Missing required field: call_ref_id" },
        { status: 400 }
      );
    }

    // Find voiceAgent by agent_slug, then customer_name, then RxOne agent_id (rxoneAgentId)
    let voiceAgentId: string | null = null;
    let agentSlug: string | null = null;
    if (payload.agent_slug) {
      const voiceAgent = await prisma.voiceAgent.findUnique({
        where: { slug: payload.agent_slug.toLowerCase() },
        select: { id: true, slug: true },
      });
      voiceAgentId = voiceAgent?.id || null;
      agentSlug = voiceAgent?.slug || null;
    }
    if (!voiceAgentId && payload.customer_name) {
      const voiceAgent = await prisma.voiceAgent.findFirst({
        where: {
          OR: [
            { slug: payload.customer_name.toLowerCase() },
            { name: { contains: payload.customer_name, mode: "insensitive" } },
          ],
        },
        select: { id: true, slug: true },
      });
      voiceAgentId = voiceAgent?.id || null;
      agentSlug = agentSlug || voiceAgent?.slug || null;
    }
    if (!voiceAgentId && rxoneAgentId) {
      const voiceAgent = await prisma.voiceAgent.findFirst({
        where: { rxoneAgentId },
        select: { id: true, slug: true },
      });
      voiceAgentId = voiceAgent?.id || null;
      agentSlug = agentSlug || voiceAgent?.slug || null;
    }

    // Parse dates
    // Telephony may send: (1) ISO with offset e.g. 2026-02-16T11:28:26+05:30 (RxOne), (2) naive IST string
    const parseISTtoUTC = (dateStr: string): Date => {
      const s = dateStr.trim();
      // Already has timezone (Z or + or - with offset) — parse as-is
      if (/[Z+]|-\d{2}:?\d{2}$/.test(s) || s.endsWith("Z")) return new Date(s);
      // Naive datetime from telephony is IST (UTC+5:30)
      const naiveUTC = new Date(s.replace(" ", "T") + "Z");
      return new Date(naiveUTC.getTime() - 5.5 * 60 * 60 * 1000);
    };
    const startedAt = payload.start_time ? parseISTtoUTC(payload.start_time) : new Date();
    const endedAt = payload.end_time ? parseISTtoUTC(payload.end_time) : null;

    // Extract data from response_data or appointment_booking_details based on agent type
    const isHealthcareAgent = agentSlug && ["artemis", "artemis-demo", "giva", "gsdm", "rova"].includes(agentSlug.toLowerCase());
    
    let extractedData: {
      full_name?: string;
      car_model?: string;
      email_id?: string;
      test_drive_interest?: string;
      caller_name?: string;
      patient_name?: string;
      doctor_name?: string;
      appointment_date?: string;
      appointment_time?: string;
      scheme_name?: string; // For GIVA
      skill_program?: string; // For GSDM
    };
    
    if (isHealthcareAgent && payload.appointment_booking_details) {
      // Extract healthcare data from appointment_booking_details
      const booking = payload.appointment_booking_details;
      const doctor = booking.doctor;
      let doctorName = "";
      if (typeof doctor === "object" && doctor !== null) {
        const parts = [
          doctor.title || "",
          doctor.first_name || "",
          doctor.middle_name || "",
          doctor.last_name || ""
        ].filter(Boolean);
        doctorName = parts.join(" ").trim();
      } else if (typeof doctor === "string") {
        doctorName = doctor;
      } else if (booking.doctor_name) {
        doctorName = booking.doctor_name;
      }
      
      extractedData = {
        caller_name: booking.caller_name || payload.customer_name || undefined,
        patient_name: booking.patient_name || undefined,
        doctor_name: doctorName || undefined,
        appointment_date: booking.appointment_date || undefined,
        appointment_time: booking.appointment_time || undefined,
      };
    } else if (isRxOnePayload(body)) {
      // For RxOne agents (GIVA, GSDM, etc.), extract from payload fields
      const rxoneBody = body as RxOnePayload;
      extractedData = {
        caller_name: rxoneBody.caller_name || undefined,
        // Try to extract scheme_name for GIVA from meta or other fields
        scheme_name: agentSlug?.toLowerCase() === "giva" 
          ? (rxoneBody.meta?.scheme_name as string || rxoneBody.appointment_booking_details?.scheme_name as string || undefined)
          : undefined,
        // Try to extract skill_program for GSDM
        skill_program: agentSlug?.toLowerCase() === "gsdm"
          ? (rxoneBody.meta?.skill_program as string || rxoneBody.meta?.program_name as string || undefined)
          : undefined,
      };
    } else {
      // For non-RxOne / automotive SI agents
      extractedData = {
        full_name: getResponseValue(payload.response_data, "name") || undefined,
        car_model: getResponseValue(payload.response_data, "model") || undefined,
        email_id: getResponseValue(payload.response_data, "email") || undefined,
        test_drive_interest: getResponseValue(payload.response_data, "test_drive") || undefined,
      };
    }

    // Build clean RxOne payload (strip out Admin UI internal fields like waybeo_payload, webhook responses)
    // This is the exact payload that was sent to the RxOne webhook endpoint
    const {
      waybeo_payload: _wp,
      call_control_event: _cce,
      si_webhook_response: _swr,
      waybeo_webhook_response: _wwr,
      waybeo_headers: _wh,
      transcript: _transcript,
      summary: _pregenSummary,
      sentiment: _pregenSentiment,
      sentimentScore: _pregenSentimentScore,
      ...cleanSIPayloadFields
    } = payload;
    const cleanSIPayload = cleanSIPayloadFields;
    const reviewStatus = computeReviewStatus(payload.response_data);

    // Use pre-generated summary/sentiment from telephony service if available,
    // otherwise generate here using Gemini API (requires GOOGLE_API_KEY in admin-ui .env)
    let summary: string | null = payload.summary || null;
    let sentiment: "POSITIVE" | "NEUTRAL" | "NEGATIVE" | null = payload.sentiment || null;
    let sentimentScore: number | null = payload.sentimentScore ?? null;

    if (!summary && payload.transcript && payload.transcript.length > 0) {
      console.log(`[Ingest] ${payload.call_ref_id}: No pre-generated summary, attempting local generation (${payload.transcript.length} transcript entries)...`);
      const analysis = await generateSummaryAndSentiment(payload.transcript, payload.call_ref_id);
      summary = analysis.summary;
      sentiment = analysis.sentiment;
      sentimentScore = analysis.sentimentScore;
      if (summary) console.log(`[Ingest] ${payload.call_ref_id}: Generated summary/sentiment OK`);
      else console.warn(`[Ingest] ${payload.call_ref_id}: Summary generation failed - set GOOGLE_API_KEY or GEMINI_API_KEY in admin-ui .env and restart`);
    } else if (summary) {
      console.log(`[Ingest] ${payload.call_ref_id}: Using pre-generated summary from telephony service`);
    } else if (!payload.transcript || payload.transcript.length === 0) {
      console.warn(`[Ingest] ${payload.call_ref_id}: No summary and no transcript (${payload.transcript?.length ?? 0} entries). Ensure telephony pushes with transcript and set GEMINI_API_KEY in telephony for pre-generated summary.`);
    }

    // Upsert the call session (update if exists, create if not)
    const callSession = await prisma.callSession.upsert({
      where: {
        callId: payload.call_ref_id,
      },
      update: {
        voiceAgentId,
        fromNumber: payload.customer_number?.toString() || null,
        startedAt,
        endedAt,
        durationSec: payload.duration || null,
        minutesBilled: payload.duration ? new Prisma.Decimal(Math.ceil(payload.duration / 60)) : null,
        outcome: mapCompletionStatus(payload.completion_status),
        extractedData: extractedData as Prisma.InputJsonValue,
        payloadJson: cleanSIPayload as unknown as Prisma.InputJsonValue,
        waybeoPayloadJson: payload.waybeo_payload as Prisma.InputJsonValue ?? undefined,
        callControlEvent: payload.call_control_event as unknown as Prisma.InputJsonValue ?? undefined,
        transcript: payload.transcript as unknown as Prisma.InputJsonValue ?? undefined,
        summary: summary ?? undefined,
        sentiment: sentiment ?? undefined,
        sentimentScore: sentimentScore !== null ? new Prisma.Decimal(sentimentScore) : undefined,
        siWebhookResponse: payload.si_webhook_response as Prisma.InputJsonValue ?? undefined,
        waybeoWebhookResponse: payload.waybeo_webhook_response as Prisma.InputJsonValue ?? undefined,
        waybeoHeaders: payload.waybeo_headers as Prisma.InputJsonValue ?? undefined,
        reviewStatus,
      },
      create: {
        callId: payload.call_ref_id,
        voiceAgentId,
        direction: "inbound",
        fromNumber: payload.customer_number?.toString() || null,
        startedAt,
        endedAt,
        durationSec: payload.duration || null,
        minutesBilled: payload.duration ? new Prisma.Decimal(Math.ceil(payload.duration / 60)) : null,
        outcome: mapCompletionStatus(payload.completion_status),
        extractedData: extractedData as Prisma.InputJsonValue,
        payloadJson: cleanSIPayload as unknown as Prisma.InputJsonValue,
        waybeoPayloadJson: payload.waybeo_payload as Prisma.InputJsonValue ?? undefined,
        callControlEvent: payload.call_control_event as unknown as Prisma.InputJsonValue ?? undefined,
        transcript: payload.transcript as unknown as Prisma.InputJsonValue ?? undefined,
        summary: summary ?? undefined,
        sentiment: sentiment ?? undefined,
        sentimentScore: sentimentScore !== null ? new Prisma.Decimal(sentimentScore) : undefined,
        siWebhookResponse: payload.si_webhook_response as Prisma.InputJsonValue ?? undefined,
        waybeoWebhookResponse: payload.waybeo_webhook_response as Prisma.InputJsonValue ?? undefined,
        waybeoHeaders: payload.waybeo_headers as Prisma.InputJsonValue ?? undefined,
        reviewStatus,
      },
    });

    console.log(`[Ingest] Call ${payload.call_ref_id} stored for agent=${agentSlug || "unknown"} (${payload.customer_name || "unknown"})${summary ? " with summary" : ""}`);

    return NextResponse.json({
      success: true,
      callSessionId: callSession.id,
      voiceAgentId,
      hospitalCode: payload.store_code,
      doctorProfile: extractedData.doctor_name,
      testDrive: extractedData.test_drive_interest,
      summary,
      sentiment,
    });
  } catch (error) {
    console.error("[Ingest] Error storing call:", error);
    return NextResponse.json(
      { error: "Failed to store call data" },
      { status: 500 }
    );
  }
}
