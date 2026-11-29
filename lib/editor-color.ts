import type { EditorColorGrade } from './editor'

export const neutralColor: EditorColorGrade = {brightness:0,contrast:100,saturation:100,temperature:0}
export const colorPresets = [
  {id:'original',label:'ต้นฉบับ',color:neutralColor},
  {id:'warm',label:'โทนอุ่น',color:{brightness:3,contrast:105,saturation:108,temperature:45}},
  {id:'cool',label:'โทนเย็น',color:{brightness:0,contrast:108,saturation:95,temperature:-45}},
  {id:'cinematic',label:'ภาพยนตร์',color:{brightness:-4,contrast:120,saturation:85,temperature:-15}},
  {id:'vintage',label:'วินเทจ',color:{brightness:8,contrast:85,saturation:70,temperature:30}},
  {id:'mono',label:'ขาวดำ',color:{brightness:0,contrast:110,saturation:0,temperature:0}},
]

/** Same sRGB coefficients and normalized offsets as backend editor_color.py. */
export function colorMatrix(color: EditorColorGrade = neutralColor): number[] {
  const contrast=color.contrast/100, saturation=color.saturation/100
  const gains=[1+color.temperature*.0015,1,1-color.temperature*.0015]
  const weights=[.2126,.7152,.0722]
  const offset=(1-contrast)/2+color.brightness/200
  return [...gains.flatMap((gain,i)=>[
    ...weights.map((weight,j)=>gain*contrast*((i===j?saturation:0)+(1-saturation)*weight)),0,gain*offset,
  ]),0,0,0,1,0]
}

export function isNeutralColor(color: EditorColorGrade = neutralColor) {
  return Object.keys(neutralColor).every(key=>color[key as keyof EditorColorGrade]===neutralColor[key as keyof EditorColorGrade])
}
