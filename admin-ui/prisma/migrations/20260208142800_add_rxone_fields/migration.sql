-- CreateEnum
CREATE TYPE "VoiceAgentEngine" AS ENUM ('PRIMARY', 'SECONDARY');

-- CreateEnum
CREATE TYPE "Accent" AS ENUM ('INDIAN', 'AMERICAN', 'BRITISH');

-- CreateEnum
CREATE TYPE "Language" AS ENUM ('ENGLISH', 'HINDI');

-- CreateEnum
CREATE TYPE "VoiceName" AS ENUM ('ANANYA', 'PRIYA', 'CHITRA', 'KAVYA', 'FARHAN', 'SHIMMER');

-- CreateEnum
CREATE TYPE "Sentiment" AS ENUM ('POSITIVE', 'NEUTRAL', 'NEGATIVE');

-- CreateEnum
CREATE TYPE "CallOutcome" AS ENUM ('COMPLETE', 'PARTIAL', 'INCOMPLETE', 'TRANSFERRED');

-- CreateEnum
CREATE TYPE "UserRole" AS ENUM ('ADMIN', 'USER');

-- CreateTable
CREATE TABLE "VoiceAgent" (
    "id" TEXT NOT NULL,
    "name" TEXT NOT NULL,
    "slug" TEXT NOT NULL,
    "phoneNumber" TEXT,
    "engine" "VoiceAgentEngine" NOT NULL DEFAULT 'PRIMARY',
    "isActive" BOOLEAN NOT NULL DEFAULT true,
    "isLive" BOOLEAN NOT NULL DEFAULT false,
    "greeting" TEXT NOT NULL DEFAULT 'Hello! Welcome. How can I help you today?',
    "accent" "Accent" NOT NULL DEFAULT 'INDIAN',
    "language" "Language" NOT NULL DEFAULT 'HINDI',
    "voiceName" "VoiceName" NOT NULL DEFAULT 'ANANYA',
    "systemInstructions" TEXT,
    "siPayloadTemplate" JSONB,
    "waybeoPayloadTemplate" JSONB,
    "siCustomerName" TEXT,
    "siEndpointUrl" TEXT,
    "siAuthHeader" TEXT,
    "waybeoEndpointUrl" TEXT,
    "waybeoAuthHeader" TEXT,
    "userId" TEXT,
    "agentId" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "VoiceAgent_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "CallFlow" (
    "id" TEXT NOT NULL,
    "voiceAgentId" TEXT NOT NULL,
    "greeting" TEXT NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "CallFlow_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "CallFlowStep" (
    "id" TEXT NOT NULL,
    "callFlowId" TEXT NOT NULL,
    "order" INTEGER NOT NULL,
    "title" TEXT NOT NULL,
    "content" TEXT NOT NULL,
    "enabled" BOOLEAN NOT NULL DEFAULT true,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "CallFlowStep_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Guardrail" (
    "id" TEXT NOT NULL,
    "voiceAgentId" TEXT NOT NULL,
    "name" TEXT NOT NULL,
    "description" TEXT,
    "ruleText" TEXT NOT NULL,
    "enabled" BOOLEAN NOT NULL DEFAULT true,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Guardrail_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "VoiceProfile" (
    "id" TEXT NOT NULL,
    "voiceAgentId" TEXT NOT NULL,
    "voiceName" TEXT NOT NULL,
    "accentNotes" TEXT,
    "settingsJson" JSONB,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "VoiceProfile_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Feedback" (
    "id" TEXT NOT NULL,
    "voiceAgentId" TEXT,
    "source" TEXT NOT NULL DEFAULT 'testing',
    "message" TEXT NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Feedback_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "CallSession" (
    "id" TEXT NOT NULL,
    "callId" TEXT,
    "voiceAgentId" TEXT,
    "engine" "VoiceAgentEngine" NOT NULL DEFAULT 'PRIMARY',
    "direction" TEXT NOT NULL DEFAULT 'inbound',
    "fromNumber" TEXT,
    "toNumber" TEXT,
    "startedAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "endedAt" TIMESTAMP(3),
    "durationSec" INTEGER,
    "minutesBilled" DECIMAL(10,2),
    "outcome" "CallOutcome",
    "transcript" JSONB,
    "summary" TEXT,
    "sentiment" "Sentiment",
    "sentimentScore" DECIMAL(3,2),
    "extractedData" JSONB,
    "analyticsJson" JSONB,
    "payloadJson" JSONB,
    "metaJson" JSONB,

    CONSTRAINT "CallSession_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Account" (
    "id" TEXT NOT NULL,
    "userId" TEXT NOT NULL,
    "type" TEXT NOT NULL,
    "provider" TEXT NOT NULL,
    "providerAccountId" TEXT NOT NULL,
    "refresh_token" TEXT,
    "access_token" TEXT,
    "expires_at" INTEGER,
    "token_type" TEXT,
    "scope" TEXT,
    "id_token" TEXT,
    "session_state" TEXT,

    CONSTRAINT "Account_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Session" (
    "id" TEXT NOT NULL,
    "sessionToken" TEXT NOT NULL,
    "userId" TEXT NOT NULL,
    "expires" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Session_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "User" (
    "id" TEXT NOT NULL,
    "name" TEXT,
    "email" TEXT,
    "username" TEXT,
    "passwordHash" TEXT,
    "role" "UserRole" NOT NULL DEFAULT 'USER',
    "customerSlug" TEXT,
    "emailVerified" TIMESTAMP(3),
    "image" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "User_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "VerificationToken" (
    "identifier" TEXT NOT NULL,
    "token" TEXT NOT NULL,
    "expires" TIMESTAMP(3) NOT NULL
);

-- CreateIndex
CREATE UNIQUE INDEX "VoiceAgent_slug_key" ON "VoiceAgent"("slug");

-- CreateIndex
CREATE INDEX "VoiceAgent_isActive_idx" ON "VoiceAgent"("isActive");

-- CreateIndex
CREATE INDEX "VoiceAgent_phoneNumber_idx" ON "VoiceAgent"("phoneNumber");

-- CreateIndex
CREATE INDEX "VoiceAgent_slug_idx" ON "VoiceAgent"("slug");

-- CreateIndex
CREATE UNIQUE INDEX "CallFlow_voiceAgentId_key" ON "CallFlow"("voiceAgentId");

-- CreateIndex
CREATE INDEX "CallFlowStep_callFlowId_idx" ON "CallFlowStep"("callFlowId");

-- CreateIndex
CREATE UNIQUE INDEX "CallFlowStep_callFlowId_order_key" ON "CallFlowStep"("callFlowId", "order");

-- CreateIndex
CREATE INDEX "Guardrail_voiceAgentId_idx" ON "Guardrail"("voiceAgentId");

-- CreateIndex
CREATE INDEX "Guardrail_enabled_idx" ON "Guardrail"("enabled");

-- CreateIndex
CREATE UNIQUE INDEX "VoiceProfile_voiceAgentId_key" ON "VoiceProfile"("voiceAgentId");

-- CreateIndex
CREATE INDEX "Feedback_voiceAgentId_idx" ON "Feedback"("voiceAgentId");

-- CreateIndex
CREATE INDEX "Feedback_createdAt_idx" ON "Feedback"("createdAt");

-- CreateIndex
CREATE UNIQUE INDEX "CallSession_callId_key" ON "CallSession"("callId");

-- CreateIndex
CREATE INDEX "CallSession_voiceAgentId_idx" ON "CallSession"("voiceAgentId");

-- CreateIndex
CREATE INDEX "CallSession_startedAt_idx" ON "CallSession"("startedAt");

-- CreateIndex
CREATE INDEX "CallSession_engine_idx" ON "CallSession"("engine");

-- CreateIndex
CREATE INDEX "CallSession_callId_idx" ON "CallSession"("callId");

-- CreateIndex
CREATE INDEX "CallSession_outcome_idx" ON "CallSession"("outcome");

-- CreateIndex
CREATE INDEX "CallSession_sentiment_idx" ON "CallSession"("sentiment");

-- CreateIndex
CREATE INDEX "Account_userId_idx" ON "Account"("userId");

-- CreateIndex
CREATE UNIQUE INDEX "Account_provider_providerAccountId_key" ON "Account"("provider", "providerAccountId");

-- CreateIndex
CREATE UNIQUE INDEX "Session_sessionToken_key" ON "Session"("sessionToken");

-- CreateIndex
CREATE INDEX "Session_userId_idx" ON "Session"("userId");

-- CreateIndex
CREATE UNIQUE INDEX "User_email_key" ON "User"("email");

-- CreateIndex
CREATE UNIQUE INDEX "User_username_key" ON "User"("username");

-- CreateIndex
CREATE UNIQUE INDEX "VerificationToken_token_key" ON "VerificationToken"("token");

-- CreateIndex
CREATE UNIQUE INDEX "VerificationToken_identifier_token_key" ON "VerificationToken"("identifier", "token");

-- AddForeignKey
ALTER TABLE "CallFlow" ADD CONSTRAINT "CallFlow_voiceAgentId_fkey" FOREIGN KEY ("voiceAgentId") REFERENCES "VoiceAgent"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CallFlowStep" ADD CONSTRAINT "CallFlowStep_callFlowId_fkey" FOREIGN KEY ("callFlowId") REFERENCES "CallFlow"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Guardrail" ADD CONSTRAINT "Guardrail_voiceAgentId_fkey" FOREIGN KEY ("voiceAgentId") REFERENCES "VoiceAgent"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "VoiceProfile" ADD CONSTRAINT "VoiceProfile_voiceAgentId_fkey" FOREIGN KEY ("voiceAgentId") REFERENCES "VoiceAgent"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Feedback" ADD CONSTRAINT "Feedback_voiceAgentId_fkey" FOREIGN KEY ("voiceAgentId") REFERENCES "VoiceAgent"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CallSession" ADD CONSTRAINT "CallSession_voiceAgentId_fkey" FOREIGN KEY ("voiceAgentId") REFERENCES "VoiceAgent"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Account" ADD CONSTRAINT "Account_userId_fkey" FOREIGN KEY ("userId") REFERENCES "User"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Session" ADD CONSTRAINT "Session_userId_fkey" FOREIGN KEY ("userId") REFERENCES "User"("id") ON DELETE CASCADE ON UPDATE CASCADE;
