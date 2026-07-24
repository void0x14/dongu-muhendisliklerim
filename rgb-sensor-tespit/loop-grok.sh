#!/bin/bash
# ═══════════════════════════════════════════════════════════
# GROK BUILD — OTONOM KALİBRASYON DÖNGÜSÜ
#
# Kaynak: Shann³ / Peter Steinberger "Agent Looping"
# DISCOVERY → PLANNING → EXECUTION → VERIFICATION → ITERATION
# Tek çıkış: BAŞARI. İterasyon limiti YOK. Hata durma nedeni DEĞİL.
#
# Kullanım:
#   ./loop-grok.sh PAD2
#   ./loop-grok.sh PAD8
# ═══════════════════════════════════════════════════════════

set +e

PAD="${1:?Kullanım: $0 PAD_X (örn: PAD2, PAD8)}"
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
ITERATION=0
LOG_FILE="${PROJECT_DIR}/loop_log_${PAD}_grok_$(date +%Y%m%d_%H%M%S).txt"

cd "$PROJECT_DIR"

echo "╔══════════════════════════════════════════════════════════╗"
echo "║  GROK BUILD — OTONOM KALİBRASYON DÖNGÜSÜ               ║"
echo "║  Hedef: $PAD doğru tanınacak                            ║"
echo "║  Duruş koşulu: TEK → calibration_reader --verify $PAD   ║"
echo "║  İterasyon limiti: YOK — çözene kadar döner              ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

while true; do
    ITERATION=$((ITERATION + 1))
    TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')

    echo "" | tee -a "$LOG_FILE"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" | tee -a "$LOG_FILE"
    echo "  İTERASYON #${ITERATION} — ${TIMESTAMP}" | tee -a "$LOG_FILE"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" | tee -a "$LOG_FILE"

    # Grok Build çağrısı
    grok --always-approve \
        --cwd "$PROJECT_DIR" \
        "GROK.md dosyasını oku. Proje dizini: ${PROJECT_DIR}

İTERASYON #${ITERATION} — Hedef: ${PAD}

SEN BİR DÖNGÜNÜN İÇİNDESİN. Bu bash script seni çözene kadar tekrar tekrar çağıracak.
Senin işin bu 5 adımı SIRAYLA takip etmek:

1. DISCOVERY: python3 calibration_reader.py --read 50 çalıştır. Sensörün ne gördüğünü anla.
2. PLANNING: Mevcut .ino kodundaki PAD_RATIO_Q15 tablosuyla karşılaştır. Neyin yanlış olduğunu tespit et.
3. EXECUTION: .ino dosyasını düzelt. arduino-cli compile --fqbn arduino:avr:uno . && arduino-cli upload --fqbn arduino:avr:uno --port /dev/ttyUSB0 . çalıştır. sleep 3.
4. VERIFICATION: python3 calibration_reader.py --verify ${PAD} çalıştır.
5. ITERATION: Eğer verify başarısızsa, NEDEN olduğunu analiz et. FARKLI yaklaşım öner.

ÖNEMLİ: İterasyon #${ITERATION}. Eğer 1'den büyükse, önceki denemeler BAŞARISIZ oldu. FARKLI şey dene." 2>&1 | tee -a "$LOG_FILE"

    sleep 3
    
    VERIFY_OUTPUT=$(python3 calibration_reader.py --verify "$PAD" 2>&1)
    VERIFY_EXIT=$?
    echo "$VERIFY_OUTPUT" | tee -a "$LOG_FILE"

    if [ $VERIFY_EXIT -eq 0 ]; then
        echo "" | tee -a "$LOG_FILE"
        echo "✅ BAŞARILI! ${PAD} doğrulandı! İterasyon: ${ITERATION}" | tee -a "$LOG_FILE"
        exit 0
    fi

    if [ $VERIFY_EXIT -eq 2 ]; then
        sleep 5
    fi

    echo "❌ İterasyon #${ITERATION} başarısız. Döngü devam ediyor..." | tee -a "$LOG_FILE"
    sleep 2
done
