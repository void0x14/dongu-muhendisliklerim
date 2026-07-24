#!/bin/bash
# ═══════════════════════════════════════════════════════════
# CLAUDE CODE — OTONOM KALİBRASYON DÖNGÜSÜ (CANLI TERMİNAL AKIŞI)
# 
# Kaynak: Shann³ / Peter Steinberger "Agent Looping"
# DISCOVERY → PLANNING → EXECUTION → VERIFICATION → ITERATION
# Tek çıkış: BAŞARI. İterasyon limiti YOK. Hata durma nedeni DEĞİL.
#
# Kullanım:
#   ./loop-claude.sh PAD2
# ═══════════════════════════════════════════════════════════

set +e

PAD="${1:?Kullanım: $0 PAD_X (örn: PAD2, PAD8)}"
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
ITERATION=0
LOG_FILE="${PROJECT_DIR}/loop_log_${PAD}_$(date +%Y%m%d_%H%M%S).txt"

cd "$PROJECT_DIR"

echo "╔══════════════════════════════════════════════════════════╗"
echo "║  CLAUDE CODE — OTONOM KALİBRASYON DÖNGÜSÜ              ║"
echo "║  Hedef: $PAD doğru tanınacak                            ║"
echo "║  Duruş koşulu: TEK → calibration_reader --verify $PAD   ║"
echo "║  İterasyon limiti: YOK — çözene kadar döner              ║"
echo "║  Log: $LOG_FILE                                          ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

while true; do
    ITERATION=$((ITERATION + 1))
    TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')

    echo "" | tee -a "$LOG_FILE"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" | tee -a "$LOG_FILE"
    echo "  İTERASYON #${ITERATION} — ${TIMESTAMP}" | tee -a "$LOG_FILE"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" | tee -a "$LOG_FILE"

    # --verbose: Claude'un her düşüncesini, tool çağrısını ve çıktısını anında terminale yazar.
    # script -f -e -q: Pseudo-TTY açarak Linux pipe tamponlamasını (buffering) tamamen engeller.
    # Çıktı anında canlı olarak terminalde görünür.
    script -f -e -q -a "$LOG_FILE" -c "claude -p \
        --verbose \
        --dangerously-skip-permissions \
        --effort high \
        \"CLAUDE.md dosyasını oku. Proje dizini: ${PROJECT_DIR}

İTERASYON #${ITERATION} — Hedef: ${PAD}

SEN BİR DÖNGÜNÜN İÇİNDESİN. Bu bash script seni çözene kadar tekrar tekrar çağıracak.
Senin işin bu 5 adımı SIRAYLA takip etmek:

1. DISCOVERY: 
   - python3 calibration_reader.py --read 50 çalıştır
   - Sensörün ne gördüğünü oku
   - Mevcut .ino kodundaki PAD_RATIO_Q15 tablosunu oku

2. PLANNING:
   - Okunan RGBC Q15 oranlarını mevcut tabloyla karşılaştır
   - ${PAD} için tablodaki değerlerin neden yanlış olduğunu tespit et
   - Düzeltme planı yap (Q15 tablosu, algoritma, ham RGBC resolver, ne gerekiyorsa)

3. EXECUTION:
   - pisutest-renk-sensoru-kalibre-kod.ino dosyasını düzelt
   - arduino-cli compile --fqbn arduino:avr:uno . çalıştır
   - arduino-cli upload --fqbn arduino:avr:uno --port /dev/ttyUSB0 . çalıştır
   - sleep 3 (Arduino reset bekle)

4. VERIFICATION:
   - python3 calibration_reader.py --verify ${PAD} çalıştır
   - Exit code 0 = BAŞARI demek
   - Exit code 1 = BAŞARISIZ demek

5. ITERATION:
   - Eğer verify başarısızsa, NEDEN olduğunu analiz et
   - Bir sonraki iterasyonda ne değiştirilmeli açıkla
   - FARKLI bir yaklaşım öner (aynı şeyi tekrar deneme)

ÖNEMLİ: Bu iterasyon #${ITERATION}. Eğer 1'den büyükse, önceki denemeler BAŞARISIZ oldu.
HER İTERASYONDA FARKLI BİR ŞEY DENE. Aynı yaklaşımı tekrarlama.\""

    CLAUDE_EXIT=$?
    
    if [ $CLAUDE_EXIT -ne 0 ]; then
        echo "⚠️  Claude Code hata döndü (exit $CLAUDE_EXIT). Döngü DEVAM EDİYOR." | tee -a "$LOG_FILE"
        sleep 3
    fi

    # Bağımsız doğrulama
    sleep 3
    echo "🔍 Bash seviyesi bağımsız doğrulama..." | tee -a "$LOG_FILE"
    
    VERIFY_OUTPUT=$(python3 calibration_reader.py --verify "$PAD" 2>&1)
    VERIFY_EXIT=$?
    echo "$VERIFY_OUTPUT" | tee -a "$LOG_FILE"

    if [ $VERIFY_EXIT -eq 0 ]; then
        echo "" | tee -a "$LOG_FILE"
        echo "╔══════════════════════════════════════════════════════════╗" | tee -a "$LOG_FILE"
        echo "║  ✅ BAŞARILI! ${PAD} doğrulandı!                        ║" | tee -a "$LOG_FILE"
        echo "║  İterasyon sayısı: ${ITERATION}                         ║" | tee -a "$LOG_FILE"
        echo "║  Zaman: $(date '+%Y-%m-%d %H:%M:%S')                    ║" | tee -a "$LOG_FILE"
        echo "║  Log: ${LOG_FILE}                                        ║" | tee -a "$LOG_FILE"
        echo "╚══════════════════════════════════════════════════════════╝" | tee -a "$LOG_FILE"
        exit 0
    fi

    if [ $VERIFY_EXIT -eq 2 ]; then
        echo "⚠️  Serial port meşgul. 5 saniye beklenip tekrar denenecek." | tee -a "$LOG_FILE"
        sleep 5
    fi

    echo "❌ İterasyon #${ITERATION} başarısız. Döngü devam ediyor..." | tee -a "$LOG_FILE"
    sleep 2
done
