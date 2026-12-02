#pragma once

// SHA-256 (FIPS 180-4) for the brain gate: policy_sha256 and training_card_sha256 in a sidecar (UNITE R10/R14).
// Covered by Hill.Sha256.Vectors (the FIPS test vectors).

#include "CoreMinimal.h"

namespace HillSha256
{
	POHILLKINGUNREAL_API FString Hex(const uint8* Data, int64 Num);
	inline FString Hex(const TArray<uint8>& Bytes) { return Hex(Bytes.GetData(), Bytes.Num()); }
	/** Hex digest of a file's bytes; empty when the file cannot be read. */
	POHILLKINGUNREAL_API FString HexFile(const FString& Path);
}
