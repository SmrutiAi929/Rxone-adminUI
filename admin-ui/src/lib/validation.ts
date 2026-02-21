import { z } from "zod";

// Voice name mapping (display name → internal name)
export const VOICE_NAMES = {
  ANANYA: "Ananya",
  PRIYA: "Priya",
  CHITRA: "Chitra",
  KAVYA: "Kavya",
  FARHAN: "Farhan",
} as const;

export const ACCENTS = {
  INDIAN: "Indian",
  AMERICAN: "American",
  BRITISH: "British",
} as const;

export const LANGUAGES = {
  ENGLISH: "English",
  HINDI: "Hindi",
} as const;

export const ENGINE_LABELS = {
  PRIMARY: "Primary",
  SECONDARY: "Secondary",
} as const;

// ---------- VoiceAgent ----------
export const createVoiceAgentSchema = z.object({
  name: z.string().min(1, "Name is required").max(100),
  slug: z.string().min(1, "Slug is required").max(50).regex(/^[a-z0-9_-]+$/, "Slug must be lowercase alphanumeric with dashes/underscores"),
  phoneNumber: z.string().optional(),
  engine: z.enum(["PRIMARY", "SECONDARY"]).default("PRIMARY"),
  greeting: z.string().min(1, "Greeting is required").max(500).default("Namaste! Aapka swagat hai. Main aapki kya madad kar sakti hoon?"),
  accent: z.enum(["INDIAN", "AMERICAN", "BRITISH"]).default("INDIAN"),
  language: z.enum(["ENGLISH", "HINDI"]).default("HINDI"),
  voiceName: z.enum(["ANANYA", "PRIYA", "CHITRA", "KAVYA", "FARHAN"]).default("ANANYA"),
  isActive: z.boolean().default(true),
  systemInstructions: z.string().max(50000).nullish(),
  // Payload templates for post-call webhooks (JSON objects)
  siPayloadTemplate: z.any().nullish(),       // RxOne webhook payload structure
  waybeoPayloadTemplate: z.any().nullish(),   // Exotel callback payload structure
  // Webhook endpoints for post-call payload delivery
  siCustomerName: z.string().max(100).nullish(),                       // RxOne customer/account name
  siEndpointUrl: z.string().url().nullish().or(z.literal("")).or(z.null()),  // RxOne webhook URL
  siAuthHeader: z.string().max(500).nullish(),                        // RxOne Authorization header
  waybeoEndpointUrl: z.string().url().nullish().or(z.literal("")).or(z.null()),  // Exotel callback URL
  waybeoAuthHeader: z.string().max(500).nullish(),                    // Exotel Authorization header
  // Saved sample payloads for reference/comparison
  siSamplePayload: z.any().nullish(),       // Original RxOne sample payload
  waybeoSamplePayload: z.any().nullish(),   // Original Exotel sample payload
  // RxOne payload: user_id and agent_id sent in post-call payload (same user_id, agent_id per agent)
  rxoneUserId: z.string().max(100).nullish(),
  rxoneAgentId: z.string().max(100).nullish(),
});

export type CreateVoiceAgentInput = z.infer<typeof createVoiceAgentSchema>;

// ---------- Call Flow ----------
export const updateCallFlowSchema = z.object({
  greeting: z.string().min(1, "Greeting is required").max(2000),
  steps: z
    .array(
      z.object({
        id: z.string().optional(),
        order: z.number().int().min(0),
        title: z.string().min(1).max(200),
        content: z.string().min(1).max(5000),
        enabled: z.boolean().default(true),
      })
    )
    .optional(),
});

export type UpdateCallFlowInput = z.infer<typeof updateCallFlowSchema>;

// ---------- Guardrail ----------
export const createGuardrailSchema = z.object({
  name: z.string().min(1, "Name is required").max(100),
  description: z.string().max(500).optional(),
  ruleText: z.string().min(1, "Rule text is required").max(2000),
  enabled: z.boolean().default(true),
});

export type CreateGuardrailInput = z.infer<typeof createGuardrailSchema>;

// ---------- Voice Profile ----------
export const upsertVoiceProfileSchema = z.object({
  voiceName: z.string().min(1).max(50),
  accentNotes: z.string().max(1000).optional(),
  settingsJson: z.any().optional(),
});

export type UpsertVoiceProfileInput = z.infer<typeof upsertVoiceProfileSchema>;

// ---------- VMN Mapping ----------
export const createVmnMappingSchema = z.object({
  vmn: z.string().min(1, "VMN is required").max(20).regex(/^\+?\d+$/, "VMN must be a valid phone number"),
  hospitalCode: z.string().min(1, "Hospital code is required").max(20),
});

export type CreateVmnMappingInput = z.infer<typeof createVmnMappingSchema>;

// ---------- Feedback ----------
export const createFeedbackSchema = z.object({
  voiceAgentId: z.string().optional(),
  source: z.string().max(50).default("testing"),
  message: z.string().min(1, "Feedback message is required").max(5000),
});

export type CreateFeedbackInput = z.infer<typeof createFeedbackSchema>;
