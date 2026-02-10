#!/usr/bin/env node
/**
 * Test RxOne login credentials
 * 
 * This script verifies that RxOneAdmin can authenticate successfully.
 */

const bcrypt = require('bcryptjs');
const { PrismaClient } = require('@prisma/client');

const prisma = new PrismaClient();

async function testLogin() {
    console.log('🔍 Testing RxOne Login Credentials...\n');

    try {
        // Fetch user from database
        const user = await prisma.user.findUnique({
            where: { username: 'RxOneAdmin' }
        });

        if (!user) {
            console.log('❌ User not found: RxOneAdmin');
            return;
        }

        console.log('✅ User found:');
        console.log(`   Username: ${user.username}`);
        console.log(`   Email: ${user.email}`);
        console.log(`   Role: ${user.role}`);
        console.log(`   Customer: ${user.customerSlug}`);
        console.log('');

        // Test password
        const testPassword = 'RxOne123!';
        const isValid = await bcrypt.compare(testPassword, user.passwordHash);

        if (isValid) {
            console.log('✅ Password verification: SUCCESS');
            console.log(`   Password "${testPassword}" is correct!`);
            console.log('');
            console.log('🎉 Login credentials are working!');
            console.log('');
            console.log('📝 Login at: http://localhost:3100');
            console.log(`   Username: ${user.username}`);
            console.log(`   Password: ${testPassword}`);
        } else {
            console.log('❌ Password verification: FAILED');
            console.log(`   Password "${testPassword}" does not match`);
        }

    } catch (error) {
        console.error('❌ Error:', error.message);
    } finally {
        await prisma.$disconnect();
    }
}

testLogin();
