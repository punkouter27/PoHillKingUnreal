#include "HillSha256.h"

#include "Misc/FileHelper.h"

namespace
{
	// first 32 bits of the fractional parts of the cube roots of the first 64 primes (FIPS 180-4 §4.2.2)
	constexpr uint32 RoundK[64] = {
		0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
		0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
		0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
		0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
		0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
		0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
		0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
		0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2 };

	inline uint32 RotR(uint32 V, uint32 N) { return (V >> N) | (V << (32 - N)); }

	void Compress(uint32 State[8], const uint8* Chunk)
	{
		uint32 W[64];
		for (int32 t = 0; t < 16; ++t)
			W[t] = (uint32)Chunk[4 * t] << 24 | (uint32)Chunk[4 * t + 1] << 16 | (uint32)Chunk[4 * t + 2] << 8 | (uint32)Chunk[4 * t + 3];
		for (int32 t = 16; t < 64; ++t)
		{
			const uint32 Sig0 = RotR(W[t - 15], 7) ^ RotR(W[t - 15], 18) ^ (W[t - 15] >> 3);
			const uint32 Sig1 = RotR(W[t - 2], 17) ^ RotR(W[t - 2], 19) ^ (W[t - 2] >> 10);
			W[t] = Sig1 + W[t - 7] + Sig0 + W[t - 16];
		}
		uint32 V[8];
		for (int32 i = 0; i < 8; ++i) V[i] = State[i];
		for (int32 t = 0; t < 64; ++t)
		{
			const uint32 Ch = (V[4] & V[5]) ^ (~V[4] & V[6]);
			const uint32 Maj = (V[0] & V[1]) ^ (V[0] & V[2]) ^ (V[1] & V[2]);
			const uint32 T1 = V[7] + (RotR(V[4], 6) ^ RotR(V[4], 11) ^ RotR(V[4], 25)) + Ch + RoundK[t] + W[t];
			const uint32 T2 = (RotR(V[0], 2) ^ RotR(V[0], 13) ^ RotR(V[0], 22)) + Maj;
			for (int32 i = 7; i > 0; --i) V[i] = V[i - 1];
			V[4] += T1;
			V[0] = T1 + T2;
		}
		for (int32 i = 0; i < 8; ++i) State[i] += V[i];
	}
}

FString HillSha256::Hex(const uint8* Data, int64 Num)
{
	uint32 State[8] = { 0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19 };
	int64 Off = 0;
	for (; Off + 64 <= Num; Off += 64) Compress(State, Data + Off);
	uint8 Pad[128] = {};
	const int64 Rest = Num - Off;
	if (Rest > 0) FMemory::Memcpy(Pad, Data + Off, Rest);
	Pad[Rest] = 0x80;
	const int32 PadLen = Rest < 56 ? 64 : 128;
	const uint64 Bits = (uint64)Num * 8;
	for (int32 k = 0; k < 8; ++k) Pad[PadLen - 1 - k] = (uint8)(Bits >> (8 * k));
	Compress(State, Pad);
	if (PadLen == 128) Compress(State, Pad + 64);
	FString Out;
	Out.Reserve(64);
	for (const uint32 Word : State) Out += FString::Printf(TEXT("%08x"), Word);
	return Out;
}

FString HillSha256::HexFile(const FString& Path)
{
	TArray<uint8> Bytes;
	return FFileHelper::LoadFileToArray(Bytes, *Path) ? Hex(Bytes) : FString();
}
