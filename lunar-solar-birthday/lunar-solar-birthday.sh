#!/bin/bash 

YOURBIRLUNAR_year="$1"
YOURBIRLUNAR_month="$2"
YOURBIRLUNAR_day="$3"

SOLARBORN_M_AND_D="${YOURBIRLUNAR_month}_${YOURBIRLUNAR_day}"
LUNAR_M_AND_D="$(lunar -b -i ${YOURBIRLUNAR_year} ${YOURBIRLUNAR_month} ${YOURBIRLUNAR_day} | grep -i "^Solar" | awk '{print $3}' | awk -F'.' '{print $2 "_" $3}')"

for i in {1..100}
do
		((YOURBIRLUNAR_year_tmp=${YOURBIRLUNAR_year}+i))
		LUNAR_M_AND_D_tmp="$(lunar -b -i ${YOURBIRLUNAR_year_tmp} ${YOURBIRLUNAR_month} ${YOURBIRLUNAR_day} | grep -i "^Solar" | awk '{print $3}' | awk -F'.' '{print $2 "_" $3}')"
		if [ "${LUNAR_M_AND_D}" == "${LUNAR_M_AND_D_tmp}" ]; then
				echo "Solar and lunar is same. Lunar is ${YOURBIRLUNAR_year_tmp} ${YOURBIRLUNAR_month} ${YOURBIRLUNAR_day}, Solar is $(lunar -b -i ${YOURBIRLUNAR_year_tmp} ${YOURBIRLUNAR_month} ${YOURBIRLUNAR_day} | grep "^Solar" | awk '{print $3}' | awk -F'.' '{print $1" "$2" "$3}')" 
		else
				:
		fi
done
