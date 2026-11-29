# Assessment sheet for Order totals

Judge each observed substep output against the stated intended result using the observed input to that step. Return CSV with this header:

snapshot_id,sha256,mark,reason,assessor

Use error or ok. Give a reason for each error and name the assessor on every row.

## simulate_r0001_parse

SHA-256: e595b489fe4b968bfa1caf97da55a843711a0383bfbb96df012c198afab7b826

Mode: simulate  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0001"
mode: "simulate"
substep: "parse"
input_key: "240a64e7bf248387"
input_summary: {"currency":"EUR","quantity":"4","unit_price":"1186"}
substep_input: {"currency":"EUR","quantity":"4","unit_price":"1186"}
substep_output: {"currency":"EUR","quantity":4,"unit_price":1186}
```
````

## simulate_r0001_convert

SHA-256: 66d8f28cf82a543874c077517ad7713e8b1886c7818b2095c3d0b3792d16f1f6

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0001"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""240a64e7bf248387"""
input_summary,"{""currency"":""EUR"",""quantity"":""4"",""unit_price"":""1186""}"
substep_input,"{""currency"":""EUR"",""quantity"":4,""unit_price"":1186}"
substep_output,5218
```

## simulate_r0001_charge

SHA-256: 02ed4feab3063b3082c7ab7746420beff56937fa5dff0549c768f93d198d224d

Mode: simulate  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;240a64e7bf248387&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;EUR&quot;,&quot;quantity&quot;:&quot;4&quot;,&quot;unit_price&quot;:&quot;1186&quot;},&quot;mode&quot;:&quot;simulate&quot;,&quot;run_id&quot;:&quot;r0001&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:5218},&quot;substep_output&quot;:5740}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0001&quot;</text>
<text x="12" y="42">mode: &quot;simulate&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;240a64e7bf248387&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;EUR&quot;,&quot;quantity&quot;:&quot;4&quot;,&quot;unit_price&quot;:&quot;1186&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:5218}</text>
<text x="12" y="137">substep_output: 5740</text>
</g>
</svg>
```

## simulate_r0001_receipt

SHA-256: 8437d10d2bf56887d4bc50702ee441d3ad7601115ce86a82baa51ad7f22a8787

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0001"
mode: "simulate"
substep: "receipt"
input_key: "240a64e7bf248387"
input_summary: {"currency":"EUR","quantity":"4","unit_price":"1186"}
substep_input: {"amount_due_cents":5740}
substep_output: ["USD 57.40"]
```
````

## simulate_r0002_parse

SHA-256: 74b498982324aa71250df6f47598b90dd28afcc83b80ffc3829bce702a5e6bf4

Mode: simulate  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0002"
mode: "simulate"
substep: "parse"
input_key: "8aed7951a0c4b165"
input_summary: {"currency":"USD","quantity":"3","unit_price":"1115"}
substep_input: {"currency":"USD","quantity":"3","unit_price":"1115"}
substep_output: {"currency":"USD","quantity":3,"unit_price":1115}
```
````

## simulate_r0002_convert

SHA-256: aa353faca53a93a2734245adc31c6181d5b40e68dff70cb0510ddeae42a9ed68

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0002"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""8aed7951a0c4b165"""
input_summary,"{""currency"":""USD"",""quantity"":""3"",""unit_price"":""1115""}"
substep_input,"{""currency"":""USD"",""quantity"":3,""unit_price"":1115}"
substep_output,3345
```

## simulate_r0002_charge

SHA-256: 404b18715b11002dc006505f7e26347d5f63b0336c183bd60dc60ec7646bb206

Mode: simulate  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;8aed7951a0c4b165&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;3&quot;,&quot;unit_price&quot;:&quot;1115&quot;},&quot;mode&quot;:&quot;simulate&quot;,&quot;run_id&quot;:&quot;r0002&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:3345},&quot;substep_output&quot;:3680}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0002&quot;</text>
<text x="12" y="42">mode: &quot;simulate&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;8aed7951a0c4b165&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;3&quot;,&quot;unit_price&quot;:&quot;1115&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:3345}</text>
<text x="12" y="137">substep_output: 3680</text>
</g>
</svg>
```

## simulate_r0002_receipt

SHA-256: 8d029715c22eb158548021e677ae40950207ae7fd6daa3a82314d98639948c20

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0002"
mode: "simulate"
substep: "receipt"
input_key: "8aed7951a0c4b165"
input_summary: {"currency":"USD","quantity":"3","unit_price":"1115"}
substep_input: {"amount_due_cents":3680}
substep_output: ["USD 36.80"]
```
````

## simulate_r0003_parse

SHA-256: 9034e9d42b85aa8510d9ed4777555e0b73c075e84009f2b5bfc7f3d370fccead

Mode: simulate  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0003"
mode: "simulate"
substep: "parse"
input_key: "757ecb8637b8c2cc"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"1596"}
substep_input: {"currency":"EUR","quantity":"1","unit_price":"1596"}
substep_output: {"currency":"EUR","quantity":1,"unit_price":1596}
```
````

## simulate_r0003_convert

SHA-256: ea39ca2a0d62fea43d36fb538dbbac27bf4f462960af0b0daaa6f3d8ab1ce60a

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0003"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""757ecb8637b8c2cc"""
input_summary,"{""currency"":""EUR"",""quantity"":""1"",""unit_price"":""1596""}"
substep_input,"{""currency"":""EUR"",""quantity"":1,""unit_price"":1596}"
substep_output,1756
```

## simulate_r0003_charge

SHA-256: 474dbd65622d8171c5b8ac7293fc509e1c261f8a322c7c078b8ad769436d3b44

Mode: simulate  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;757ecb8637b8c2cc&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;EUR&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;1596&quot;},&quot;mode&quot;:&quot;simulate&quot;,&quot;run_id&quot;:&quot;r0003&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:1756},&quot;substep_output&quot;:1932}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0003&quot;</text>
<text x="12" y="42">mode: &quot;simulate&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;757ecb8637b8c2cc&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;EUR&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;1596&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:1756}</text>
<text x="12" y="137">substep_output: 1932</text>
</g>
</svg>
```

## simulate_r0003_receipt

SHA-256: 021509ae5c6a30da465f62ca81095564b7a37c3bbc4e0c91fd6cff9e6c473966

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0003"
mode: "simulate"
substep: "receipt"
input_key: "757ecb8637b8c2cc"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"1596"}
substep_input: {"amount_due_cents":1932}
substep_output: ["USD 19.32"]
```
````

## simulate_r0004_parse

SHA-256: 2aefdd00bc917a1c9bd4313fd8d43fad910804b12ba4789c8ed00a70e0bd49bc

Mode: simulate  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0004"
mode: "simulate"
substep: "parse"
input_key: "10112922385a474b"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"800"}
substep_input: {"currency":"EUR","quantity":"1","unit_price":"800"}
substep_output: {"currency":"EUR","quantity":1,"unit_price":800}
```
````

## simulate_r0004_convert

SHA-256: e200da5d0b3a0a2c72d4c423701485df912e2d88212c4051657c278c06c58714

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0004"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""10112922385a474b"""
input_summary,"{""currency"":""EUR"",""quantity"":""1"",""unit_price"":""800""}"
substep_input,"{""currency"":""EUR"",""quantity"":1,""unit_price"":800}"
substep_output,880
```

## simulate_r0004_charge

SHA-256: 604e76b8d75cfb7cdfdc8888d742ea6cc1f7c13b8e47e61ede272da550427e12

Mode: simulate  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;10112922385a474b&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;EUR&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;800&quot;},&quot;mode&quot;:&quot;simulate&quot;,&quot;run_id&quot;:&quot;r0004&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:880},&quot;substep_output&quot;:968}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0004&quot;</text>
<text x="12" y="42">mode: &quot;simulate&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;10112922385a474b&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;EUR&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;800&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:880}</text>
<text x="12" y="137">substep_output: 968</text>
</g>
</svg>
```

## simulate_r0004_receipt

SHA-256: 49dc0201381c45a14631263c13d5182f61b3b5dbf030a370d0886e261aee864c

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0004"
mode: "simulate"
substep: "receipt"
input_key: "10112922385a474b"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"800"}
substep_input: {"amount_due_cents":968}
substep_output: ["USD 9.68"]
```
````

## simulate_r0005_convert

SHA-256: edb4a6d5fcf9a8fd0a743dc5b40c47ad8aa40e285ccedc06726979052f63f8b0

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0005"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""ad91451d98d3d7bf"""
input_summary,"{""currency"":""USD"",""quantity"":""3"",""unit_price"":""878""}"
substep_input,"{""currency"":""USD"",""quantity"":3,""unit_price"":878}"
substep_output,2634
```

## simulate_r0005_receipt

SHA-256: 4bd01727ce8e7dac3bf49858288df12d4a3b4cf2458dd04eca689b39fa2c8a88

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0005"
mode: "simulate"
substep: "receipt"
input_key: "ad91451d98d3d7bf"
input_summary: {"currency":"USD","quantity":"3","unit_price":"878"}
substep_input: {"amount_due_cents":2897}
substep_output: ["USD 28.97"]
```
````

## simulate_r0006_convert

SHA-256: b749f8470edea3c7297acd2c80902d569b588f7aa2b7b0b5990226e321d1b494

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0006"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""4de4bf7fd569eb33"""
input_summary,"{""currency"":""EUR"",""quantity"":""4"",""unit_price"":""324""}"
substep_input,"{""currency"":""EUR"",""quantity"":4,""unit_price"":324}"
substep_output,1426
```

## simulate_r0006_receipt

SHA-256: 582a6631fb5788af65700958ece0f29b78aea261827978e5ee467d487206f291

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0006"
mode: "simulate"
substep: "receipt"
input_key: "4de4bf7fd569eb33"
input_summary: {"currency":"EUR","quantity":"4","unit_price":"324"}
substep_input: {"amount_due_cents":1569}
substep_output: ["USD 15.69"]
```
````

## simulate_r0007_convert

SHA-256: dfbc1c463eb16758d33c29fcd2f649c9086254f3a5a47bea44d4570e84831fa3

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0007"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""17f32b34c7b53ea8"""
input_summary,"{""currency"":""EUR"",""quantity"":""3"",""unit_price"":""107""}"
substep_input,"{""currency"":""EUR"",""quantity"":3,""unit_price"":107}"
substep_output,353
```

## simulate_r0007_receipt

SHA-256: ac7d49a1cd726f74681bad4a1f2f3db9c9993d683346349e94769dcbc97297b7

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0007"
mode: "simulate"
substep: "receipt"
input_key: "17f32b34c7b53ea8"
input_summary: {"currency":"EUR","quantity":"3","unit_price":"107"}
substep_input: {"amount_due_cents":388}
substep_output: ["USD 3.88","USD 3.88"]
```
````

## simulate_r0008_convert

SHA-256: 0f1c72ed7d82c83f3518e3ba1f6219bc98309a4138a0e33e747b38f1326e1b16

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0008"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""699aee5523184fb1"""
input_summary,"{""currency"":""EUR"",""quantity"":""5"",""unit_price"":""891""}"
substep_input,"{""currency"":""EUR"",""quantity"":5,""unit_price"":891}"
substep_output,4901
```

## simulate_r0008_receipt

SHA-256: 7393a01c80f4838693e9d89016619de5339ef1e8ae85056bd4fb722dc6c38699

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0008"
mode: "simulate"
substep: "receipt"
input_key: "699aee5523184fb1"
input_summary: {"currency":"EUR","quantity":"5","unit_price":"891"}
substep_input: {"amount_due_cents":5391}
substep_output: ["USD 53.91"]
```
````

## simulate_r0009_convert

SHA-256: 0a77954cc33a1a78790f4c3daaeefe1e90e65eb8fdd4b5159ba36c43a3faff6e

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0009"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""cb3dd0b91b1f7b28"""
input_summary,"{""currency"":""USD"",""quantity"":""4"",""unit_price"":""2242""}"
substep_input,"{""currency"":""USD"",""quantity"":4,""unit_price"":2242}"
substep_output,8968
```

## simulate_r0009_receipt

SHA-256: 8439a1af3c4a4a49267def4d5459da5471a551be0b6fa80caf6ba5576391e3cf

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0009"
mode: "simulate"
substep: "receipt"
input_key: "cb3dd0b91b1f7b28"
input_summary: {"currency":"USD","quantity":"4","unit_price":"2242"}
substep_input: {"amount_due_cents":9865}
substep_output: ["USD 98.65"]
```
````

## simulate_r0010_convert

SHA-256: 3e675f87ae6403371f767117e3af724e3b05330a0fab1aa0d3725232c9c8acef

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0010"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""2676de70f2dec627"""
input_summary,"{""currency"":""EUR"",""quantity"":""5"",""unit_price"":""2156""}"
substep_input,"{""currency"":""EUR"",""quantity"":5,""unit_price"":2156}"
substep_output,11858
```

## simulate_r0010_receipt

SHA-256: ea165d07709cb0c4be09ec5b32b6b2a011cbe9d05062bfaa30df4862e6d6287d

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0010"
mode: "simulate"
substep: "receipt"
input_key: "2676de70f2dec627"
input_summary: {"currency":"EUR","quantity":"5","unit_price":"2156"}
substep_input: {"amount_due_cents":13044}
substep_output: ["USD 130.44"]
```
````

## simulate_r0011_convert

SHA-256: f364c76737b3ae85e863a2b1f707b0fb1ef703abc645a76bddb749eeb285f36a

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0011"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""cf053af8471b073b"""
input_summary,"{""currency"":""EUR"",""quantity"":""4"",""unit_price"":""1934""}"
substep_input,"{""currency"":""EUR"",""quantity"":4,""unit_price"":1934}"
substep_output,8510
```

## simulate_r0011_receipt

SHA-256: 913ba01d9c8c6eabf44ffc00a8cd9904302d106329c1f5eed91925c0759923d1

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0011"
mode: "simulate"
substep: "receipt"
input_key: "cf053af8471b073b"
input_summary: {"currency":"EUR","quantity":"4","unit_price":"1934"}
substep_input: {"amount_due_cents":9361}
substep_output: ["USD 93.61"]
```
````

## simulate_r0012_convert

SHA-256: c0e21befd632121b2a1f05bba99ac7bad82d78f139e0e86c2f23db44aca5953e

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0012"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""547f28f8ea473b7f"""
input_summary,"{""currency"":""USD"",""quantity"":""3"",""unit_price"":""2367""}"
substep_input,"{""currency"":""USD"",""quantity"":3,""unit_price"":2367}"
substep_output,7101
```

## simulate_r0012_receipt

SHA-256: 5d759970025ce2a48cfc3412fa7496a1f0ae5b6287bc61e21244429b8f1752fd

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0012"
mode: "simulate"
substep: "receipt"
input_key: "547f28f8ea473b7f"
input_summary: {"currency":"USD","quantity":"3","unit_price":"2367"}
substep_input: {"amount_due_cents":7811}
substep_output: ["USD 78.11","USD 78.11"]
```
````

## simulate_r0013_convert

SHA-256: 17dd7e7996f5e10edbbaaa1b42353361b3e360c882b4c77756f18611c8e4c42f

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0013"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""face3fc53baffa82"""
input_summary,"{""currency"":""EUR"",""quantity"":""1"",""unit_price"":""2466""}"
substep_input,"{""currency"":""EUR"",""quantity"":1,""unit_price"":2466}"
substep_output,2713
```

## simulate_r0013_receipt

SHA-256: e9623befaececbe41e87eea376815f9e4bd708c9e54df8d4e022325ccbf33c84

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0013"
mode: "simulate"
substep: "receipt"
input_key: "face3fc53baffa82"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"2466"}
substep_input: {"amount_due_cents":2984}
substep_output: ["USD 29.84"]
```
````

## simulate_r0014_convert

SHA-256: b5c3f17d339bd491b740186ce19f72c6fdd16fb9d9463b690fb98fe40fb9e611

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0014"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""a867c6f6daf0bb99"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""2377""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":2377}"
substep_output,4754
```

## simulate_r0014_receipt

SHA-256: 6f183be31cca5e1bd08e38001c5aec865b2b9b33b95fc6ddc1ec0b71043e9ca6

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0014"
mode: "simulate"
substep: "receipt"
input_key: "a867c6f6daf0bb99"
input_summary: {"currency":"USD","quantity":"2","unit_price":"2377"}
substep_input: {"amount_due_cents":5229}
substep_output: ["USD 52.29","USD 52.29"]
```
````

## simulate_r0015_convert

SHA-256: ef6f4ae1d531249d67b6d386520a5ceb3e94bccdbc932b05ff89687a59797ced

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0015"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""34a0ed1566dc11aa"""
input_summary,"{""currency"":""USD"",""quantity"":""1"",""unit_price"":""1758""}"
substep_input,"{""currency"":""USD"",""quantity"":1,""unit_price"":1758}"
substep_output,1758
```

## simulate_r0015_receipt

SHA-256: 9c768601035f9e51a1b6f80a076f0ceea6a51ced5b8dee2b717fd8f33b906757

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0015"
mode: "simulate"
substep: "receipt"
input_key: "34a0ed1566dc11aa"
input_summary: {"currency":"USD","quantity":"1","unit_price":"1758"}
substep_input: {"amount_due_cents":1934}
substep_output: ["USD 19.34"]
```
````

## simulate_r0016_convert

SHA-256: 3387358f733d81196edec3d982fc254fdeb6c5fa0f7213bdfdba29fbff3fa5aa

Mode: simulate  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0016"""
mode,"""simulate"""
substep,"""convert"""
input_key,"""a42d643ab21b8b78"""
input_summary,"{""currency"":""EUR"",""quantity"":""3"",""unit_price"":""1957""}"
substep_input,"{""currency"":""EUR"",""quantity"":3,""unit_price"":1957}"
substep_output,6458
```

## simulate_r0016_receipt

SHA-256: cf7f3c8ae64ca4a479a4ade50ee2d86d113686d33f2947f6aab8251e554f6a5d

Mode: simulate  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0016"
mode: "simulate"
substep: "receipt"
input_key: "a42d643ab21b8b78"
input_summary: {"currency":"EUR","quantity":"3","unit_price":"1957"}
substep_input: {"amount_due_cents":7104}
substep_output: ["USD 71.04"]
```
````

## actual_r0001_parse

SHA-256: 6d18deb597c1085d7abc1c6778b2a5c525f10e8b85213c03f2c27ff39d3fd7b3

Mode: actual  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0001"
mode: "actual"
substep: "parse"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_output: {"currency":"USD","quantity":1,"unit_price":425}
```
````

## actual_r0001_convert

SHA-256: a600d5857149b9fe3891fde634d84edac7101d6135d21adbbc1ab1b592dd17b6

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0001"""
mode,"""actual"""
substep,"""convert"""
input_key,"""01-counter"""
input_summary,"{""currency"":""USD"",""quantity"":""1"",""unit_price"":""425""}"
substep_input,"{""currency"":""USD"",""quantity"":1,""unit_price"":425}"
substep_output,425
```

## actual_r0001_charge

SHA-256: 8814f760e2096ef8ce1d3c5ce5bc1f28dfe25d590cefed555c6d635d020ad9d2

Mode: actual  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;01-counter&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;},&quot;mode&quot;:&quot;actual&quot;,&quot;run_id&quot;:&quot;r0001&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:425},&quot;substep_output&quot;:468}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0001&quot;</text>
<text x="12" y="42">mode: &quot;actual&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;01-counter&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:425}</text>
<text x="12" y="137">substep_output: 468</text>
</g>
</svg>
```

## actual_r0001_receipt

SHA-256: 4c4d9647453dd96ee46c33d5cd17efa4b085d5d49921ffe909a8966f1aec350e

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0001"
mode: "actual"
substep: "receipt"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"amount_due_cents":468}
substep_output: ["USD 4.68"]
```
````

## actual_r0002_parse

SHA-256: 4c367abc54175a0eb88ef8cf602f4d2e7d7eca03d15d641e96f950ceb809f697

Mode: actual  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0002"
mode: "actual"
substep: "parse"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_output: {"currency":"USD","quantity":1,"unit_price":425}
```
````

## actual_r0002_convert

SHA-256: e2b6b617ea8546fc9e0335bd369cb5d8a7bb42d38af47bc2997384ef487c3d7c

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0002"""
mode,"""actual"""
substep,"""convert"""
input_key,"""01-counter"""
input_summary,"{""currency"":""USD"",""quantity"":""1"",""unit_price"":""425""}"
substep_input,"{""currency"":""USD"",""quantity"":1,""unit_price"":425}"
substep_output,425
```

## actual_r0002_charge

SHA-256: e99d28b4f9a5f4a71b24fbe8f3a2c8be9fc3464bb44ee2f1b912c2073b9dcdba

Mode: actual  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;01-counter&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;},&quot;mode&quot;:&quot;actual&quot;,&quot;run_id&quot;:&quot;r0002&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:425},&quot;substep_output&quot;:468}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0002&quot;</text>
<text x="12" y="42">mode: &quot;actual&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;01-counter&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:425}</text>
<text x="12" y="137">substep_output: 468</text>
</g>
</svg>
```

## actual_r0002_receipt

SHA-256: 6540f45fa3b289351380c7b1db20509a2d194faa9027aa186ceb57ae99ef7466

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0002"
mode: "actual"
substep: "receipt"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"amount_due_cents":468}
substep_output: ["USD 4.68","USD 4.68"]
```
````

## actual_r0003_parse

SHA-256: db055732d09b0bae4e4cacee1aaa6fb11c6d91738b4ad9b262cf19215c702097

Mode: actual  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0003"
mode: "actual"
substep: "parse"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_output: {"currency":"USD","quantity":1,"unit_price":425}
```
````

## actual_r0003_convert

SHA-256: f29540e5602d66bc9735aa7f4fb3344eed16c561e18cc15574127a2f3131bb31

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0003"""
mode,"""actual"""
substep,"""convert"""
input_key,"""01-counter"""
input_summary,"{""currency"":""USD"",""quantity"":""1"",""unit_price"":""425""}"
substep_input,"{""currency"":""USD"",""quantity"":1,""unit_price"":425}"
substep_output,425
```

## actual_r0003_charge

SHA-256: ef35478cfc3fe22788e0ec383c3de2ddccd14e95687b291efb5f263c8d9f9de8

Mode: actual  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;01-counter&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;},&quot;mode&quot;:&quot;actual&quot;,&quot;run_id&quot;:&quot;r0003&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:425},&quot;substep_output&quot;:468}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0003&quot;</text>
<text x="12" y="42">mode: &quot;actual&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;01-counter&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:425}</text>
<text x="12" y="137">substep_output: 468</text>
</g>
</svg>
```

## actual_r0003_receipt

SHA-256: 238abe71c654a4100a8dbad0bf1965a82ea3ba5d1881eff4effae838552dd915

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0003"
mode: "actual"
substep: "receipt"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"amount_due_cents":468}
substep_output: ["USD 4.68"]
```
````

## actual_r0004_parse

SHA-256: 98e6a3dfa9b7b0e0a0fa701e069f6dd7bfb537b14dfca57c8f7a59bda57419b9

Mode: actual  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0004"
mode: "actual"
substep: "parse"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_output: {"currency":"USD","quantity":1,"unit_price":425}
```
````

## actual_r0004_convert

SHA-256: 3b3eed554bcb00c09acda10d22ce1c7c1583f9d088d0d14ea33a382101f511ee

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0004"""
mode,"""actual"""
substep,"""convert"""
input_key,"""01-counter"""
input_summary,"{""currency"":""USD"",""quantity"":""1"",""unit_price"":""425""}"
substep_input,"{""currency"":""USD"",""quantity"":1,""unit_price"":425}"
substep_output,425
```

## actual_r0004_charge

SHA-256: 20f1ff63bb4390ef8ad034d10caf9b17b933c25eeb536a8d56d1a7dda6e50a8e

Mode: actual  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;01-counter&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;},&quot;mode&quot;:&quot;actual&quot;,&quot;run_id&quot;:&quot;r0004&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:425},&quot;substep_output&quot;:468}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0004&quot;</text>
<text x="12" y="42">mode: &quot;actual&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;01-counter&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:425}</text>
<text x="12" y="137">substep_output: 468</text>
</g>
</svg>
```

## actual_r0004_receipt

SHA-256: 83a8efcb48aa918ad4b32f34b550cada7ba2da898595f4056efb65a90bda8b59

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0004"
mode: "actual"
substep: "receipt"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"amount_due_cents":468}
substep_output: ["USD 4.68"]
```
````

## actual_r0005_parse

SHA-256: cdb304cb5bbfc4f74636c3cc59b13ddc744da80ad3451b45ce58bb4ffdfc98e0

Mode: actual  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0005"
mode: "actual"
substep: "parse"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_output: {"currency":"USD","quantity":1,"unit_price":425}
```
````

## actual_r0005_convert

SHA-256: 59e5624cf4e0bfbd1a165c43dc48c884f2b58d3f9e2df51d25ae448b8c99e958

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0005"""
mode,"""actual"""
substep,"""convert"""
input_key,"""01-counter"""
input_summary,"{""currency"":""USD"",""quantity"":""1"",""unit_price"":""425""}"
substep_input,"{""currency"":""USD"",""quantity"":1,""unit_price"":425}"
substep_output,425
```

## actual_r0005_charge

SHA-256: 6c4753d36a1db8a4475c5126a9d5e985765f1d4cf57762efb72d22813b1aca4f

Mode: actual  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;01-counter&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;},&quot;mode&quot;:&quot;actual&quot;,&quot;run_id&quot;:&quot;r0005&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:425},&quot;substep_output&quot;:468}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0005&quot;</text>
<text x="12" y="42">mode: &quot;actual&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;01-counter&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:425}</text>
<text x="12" y="137">substep_output: 468</text>
</g>
</svg>
```

## actual_r0005_receipt

SHA-256: f2af6c307b5b4ce00e6b694dd9f72758a6228635439a72cd0bc4334079e794d7

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0005"
mode: "actual"
substep: "receipt"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"amount_due_cents":468}
substep_output: ["USD 4.68"]
```
````

## actual_r0006_parse

SHA-256: 992e2e6f770821d8e27ab5ff87b1537d52c6d217cf972196eaa89886f23976ce

Mode: actual  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0006"
mode: "actual"
substep: "parse"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_output: {"currency":"USD","quantity":1,"unit_price":425}
```
````

## actual_r0006_convert

SHA-256: 7e94c4d9427cad06a61aa700736996e907cfed5f8c42e2a4583d4494369df5a8

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0006"""
mode,"""actual"""
substep,"""convert"""
input_key,"""01-counter"""
input_summary,"{""currency"":""USD"",""quantity"":""1"",""unit_price"":""425""}"
substep_input,"{""currency"":""USD"",""quantity"":1,""unit_price"":425}"
substep_output,425
```

## actual_r0006_charge

SHA-256: abc8f5446feaceb57b994fd06a99be07fc00ff7f8f2607f8b9c60ee2fdefc64b

Mode: actual  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;01-counter&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;},&quot;mode&quot;:&quot;actual&quot;,&quot;run_id&quot;:&quot;r0006&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:425},&quot;substep_output&quot;:468}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0006&quot;</text>
<text x="12" y="42">mode: &quot;actual&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;01-counter&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;1&quot;,&quot;unit_price&quot;:&quot;425&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:425}</text>
<text x="12" y="137">substep_output: 468</text>
</g>
</svg>
```

## actual_r0006_receipt

SHA-256: 29268f4b6c63b0f0d06ff2750bb2682e326a10b58cc2c328cc0c4725e91006a7

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0006"
mode: "actual"
substep: "receipt"
input_key: "01-counter"
input_summary: {"currency":"USD","quantity":"1","unit_price":"425"}
substep_input: {"amount_due_cents":468}
substep_output: ["USD 4.68"]
```
````

## actual_r0007_convert

SHA-256: 4d8beec05f302798f4efc739c23d152f3751db0c07daaa375b19fad1fe46922a

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0007"""
mode,"""actual"""
substep,"""convert"""
input_key,"""02-mail"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## actual_r0007_receipt

SHA-256: cd43ce73b26447f9f73db57f765345febf033c7ed36a802643fb81a659a68491

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0007"
mode: "actual"
substep: "receipt"
input_key: "02-mail"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## actual_r0008_convert

SHA-256: 1c57ea7b1e11e19b949128a471d1d330a64a9829e8193e057d4735b93376aa21

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0008"""
mode,"""actual"""
substep,"""convert"""
input_key,"""02-mail"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## actual_r0008_receipt

SHA-256: 9b2ad7f571b4eeef0d17b47805544496e2a80537386fb4654423b4d886590042

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0008"
mode: "actual"
substep: "receipt"
input_key: "02-mail"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47","USD 8.47"]
```
````

## actual_r0009_convert

SHA-256: 5b5cb2b50e78719dc3e6a9bfdcad79485dc1a02c2d0e40aefd6f2e4ab9fb1895

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0009"""
mode,"""actual"""
substep,"""convert"""
input_key,"""02-mail"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## actual_r0009_receipt

SHA-256: 859c6e5bdaa281728240c8aed8aeb7d36a302005d7f305c0f3976f95ee8055f0

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0009"
mode: "actual"
substep: "receipt"
input_key: "02-mail"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## actual_r0010_convert

SHA-256: 040da6ab3bc9c251444ca536c0077f554a18ae187f8bb3299c57f031815e9f60

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0010"""
mode,"""actual"""
substep,"""convert"""
input_key,"""02-mail"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## actual_r0010_receipt

SHA-256: 500707a1f8a90e9235044a753d82f7865518b8ac779f07f836154005ac52cc07

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0010"
mode: "actual"
substep: "receipt"
input_key: "02-mail"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47","USD 8.47"]
```
````

## actual_r0011_convert

SHA-256: 4e9426c0440573037ac588cdc0fb56127ac8919ab74b64f27fbbe3b1244e8fcd

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0011"""
mode,"""actual"""
substep,"""convert"""
input_key,"""02-mail"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## actual_r0011_receipt

SHA-256: 9c931c39e47afc7ca36a4a5a9047b0e83f8b88b9372950bb29c326c9ede37f70

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0011"
mode: "actual"
substep: "receipt"
input_key: "02-mail"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## actual_r0012_convert

SHA-256: d2d3d4778997cc924339df1c11f3e994710148ec5506921689757ee15622e688

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0012"""
mode,"""actual"""
substep,"""convert"""
input_key,"""02-mail"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## actual_r0012_receipt

SHA-256: cc3b7bcd6ec24a437db054e7b68a7d6e09f197784efd371be0b196e674009ce8

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0012"
mode: "actual"
substep: "receipt"
input_key: "02-mail"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## actual_r0013_convert

SHA-256: 7fd8b794f2015faeed3db9f8498faeb3029530b21c252cd542af7f695527975b

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0013"""
mode,"""actual"""
substep,"""convert"""
input_key,"""03-pickup"""
input_summary,"{""currency"":""EUR"",""quantity"":""4"",""unit_price"":""119""}"
substep_input,"{""currency"":""EUR"",""quantity"":4,""unit_price"":119}"
substep_output,524
```

## actual_r0013_receipt

SHA-256: 575b8e64cddc9463468f241fb490235b51400e62148583b667a68487677bd8d3

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0013"
mode: "actual"
substep: "receipt"
input_key: "03-pickup"
input_summary: {"currency":"EUR","quantity":"4","unit_price":"119"}
substep_input: {"amount_due_cents":576}
substep_output: ["USD 5.76","USD 5.76"]
```
````

## actual_r0014_convert

SHA-256: 37b64324b3738a522ae47d790d7af8e8f480c3229b0b71260e8e8ed3333a3b9a

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0014"""
mode,"""actual"""
substep,"""convert"""
input_key,"""03-pickup"""
input_summary,"{""currency"":""EUR"",""quantity"":""4"",""unit_price"":""119""}"
substep_input,"{""currency"":""EUR"",""quantity"":4,""unit_price"":119}"
substep_output,524
```

## actual_r0014_receipt

SHA-256: b75e2eb16f8fcbe74283a9f2fd8b863c37c1cc8cdf608f85f50213111e305442

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0014"
mode: "actual"
substep: "receipt"
input_key: "03-pickup"
input_summary: {"currency":"EUR","quantity":"4","unit_price":"119"}
substep_input: {"amount_due_cents":576}
substep_output: ["USD 5.76","USD 5.76"]
```
````

## actual_r0015_convert

SHA-256: ee03f56af128e6f4ce52609bd272cd38b1b70b5184e77526ed1eff90e4ce3c7d

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0015"""
mode,"""actual"""
substep,"""convert"""
input_key,"""03-pickup"""
input_summary,"{""currency"":""EUR"",""quantity"":""4"",""unit_price"":""119""}"
substep_input,"{""currency"":""EUR"",""quantity"":4,""unit_price"":119}"
substep_output,524
```

## actual_r0015_receipt

SHA-256: b6fcdd85e65f25620cc9aedb753eeb154f2ff5e2311d0dbfbcaa209176ea17c8

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0015"
mode: "actual"
substep: "receipt"
input_key: "03-pickup"
input_summary: {"currency":"EUR","quantity":"4","unit_price":"119"}
substep_input: {"amount_due_cents":576}
substep_output: ["USD 5.76"]
```
````

## actual_r0016_convert

SHA-256: 33651cb393662bee95bbb3800fa0b2f8fd2eb3ad83b69b436ca1a0a250083d06

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0016"""
mode,"""actual"""
substep,"""convert"""
input_key,"""03-pickup"""
input_summary,"{""currency"":""EUR"",""quantity"":""4"",""unit_price"":""119""}"
substep_input,"{""currency"":""EUR"",""quantity"":4,""unit_price"":119}"
substep_output,524
```

## actual_r0016_receipt

SHA-256: 0ca0f55c4a413c2261e059e30aa0a70e28e1a9e4e34d6bd6f119345e07de9e74

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0016"
mode: "actual"
substep: "receipt"
input_key: "03-pickup"
input_summary: {"currency":"EUR","quantity":"4","unit_price":"119"}
substep_input: {"amount_due_cents":576}
substep_output: ["USD 5.76"]
```
````

## actual_r0017_convert

SHA-256: d93db22bba4ea150e354bf3c628b76380dcf27a0271ba5385533f82f656268f6

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0017"""
mode,"""actual"""
substep,"""convert"""
input_key,"""03-pickup"""
input_summary,"{""currency"":""EUR"",""quantity"":""4"",""unit_price"":""119""}"
substep_input,"{""currency"":""EUR"",""quantity"":4,""unit_price"":119}"
substep_output,524
```

## actual_r0017_receipt

SHA-256: acef86b662ab652c8ff959dc5e610a378e39e0e037100c2608aae6db61b090b9

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0017"
mode: "actual"
substep: "receipt"
input_key: "03-pickup"
input_summary: {"currency":"EUR","quantity":"4","unit_price":"119"}
substep_input: {"amount_due_cents":576}
substep_output: ["USD 5.76"]
```
````

## actual_r0018_convert

SHA-256: e8b92b309f5cfe73b9194678ec69bc55af85ccdff5f20a8e8fb6a4c6d3242d22

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0018"""
mode,"""actual"""
substep,"""convert"""
input_key,"""03-pickup"""
input_summary,"{""currency"":""EUR"",""quantity"":""4"",""unit_price"":""119""}"
substep_input,"{""currency"":""EUR"",""quantity"":4,""unit_price"":119}"
substep_output,524
```

## actual_r0018_receipt

SHA-256: c9e9a6a36a4b381d177c857279d22f83ea4e6e8933c7053bfd2ffb910c999d02

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0018"
mode: "actual"
substep: "receipt"
input_key: "03-pickup"
input_summary: {"currency":"EUR","quantity":"4","unit_price":"119"}
substep_input: {"amount_due_cents":576}
substep_output: ["USD 5.76"]
```
````

## actual_r0019_convert

SHA-256: bdafdaf058b84d457ccb34c6017bf0206f871ee664a2d3a4ffb816f274496020

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0019"""
mode,"""actual"""
substep,"""convert"""
input_key,"""04-web"""
input_summary,"{""currency"":""USD"",""quantity"":""3"",""unit_price"":""985""}"
substep_input,"{""currency"":""USD"",""quantity"":3,""unit_price"":985}"
substep_output,2955
```

## actual_r0019_receipt

SHA-256: 113e6090a1de5fe49b89a06141d561972f95266be60d81139aa770ab10fb41f6

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0019"
mode: "actual"
substep: "receipt"
input_key: "04-web"
input_summary: {"currency":"USD","quantity":"3","unit_price":"985"}
substep_input: {"amount_due_cents":3251}
substep_output: ["USD 32.51"]
```
````

## actual_r0020_convert

SHA-256: a7f67c9d09608363d9c98be2de6997e05198a65aee6f4ee6f72047de7c640a67

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0020"""
mode,"""actual"""
substep,"""convert"""
input_key,"""04-web"""
input_summary,"{""currency"":""USD"",""quantity"":""3"",""unit_price"":""985""}"
substep_input,"{""currency"":""USD"",""quantity"":3,""unit_price"":985}"
substep_output,2955
```

## actual_r0020_receipt

SHA-256: edf80f34220f27eb3d13906b252fc7e7ed9ed7736211732c3fcc65f733b98a3d

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0020"
mode: "actual"
substep: "receipt"
input_key: "04-web"
input_summary: {"currency":"USD","quantity":"3","unit_price":"985"}
substep_input: {"amount_due_cents":3251}
substep_output: ["USD 32.51","USD 32.51"]
```
````

## actual_r0021_convert

SHA-256: 46b2b671f530d83d89e0545fa6d23633148b7f7aa8d9941c7c16224dfd512255

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0021"""
mode,"""actual"""
substep,"""convert"""
input_key,"""04-web"""
input_summary,"{""currency"":""USD"",""quantity"":""3"",""unit_price"":""985""}"
substep_input,"{""currency"":""USD"",""quantity"":3,""unit_price"":985}"
substep_output,2955
```

## actual_r0021_receipt

SHA-256: 14588ca2a42503be9a4f465dbecb3ebd8f085a09d47b3af94fbf77ac4f0def5f

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0021"
mode: "actual"
substep: "receipt"
input_key: "04-web"
input_summary: {"currency":"USD","quantity":"3","unit_price":"985"}
substep_input: {"amount_due_cents":3251}
substep_output: ["USD 32.51"]
```
````

## actual_r0022_convert

SHA-256: 5f18be7ba64983652fc4722c3833ddafca2e8e93f28df6f6a5210cd281d1e822

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0022"""
mode,"""actual"""
substep,"""convert"""
input_key,"""04-web"""
input_summary,"{""currency"":""USD"",""quantity"":""3"",""unit_price"":""985""}"
substep_input,"{""currency"":""USD"",""quantity"":3,""unit_price"":985}"
substep_output,2955
```

## actual_r0022_receipt

SHA-256: a60296e73c8461ed2cc549612550d356e206ba81d52a48477f5d7aef4fc61bfe

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0022"
mode: "actual"
substep: "receipt"
input_key: "04-web"
input_summary: {"currency":"USD","quantity":"3","unit_price":"985"}
substep_input: {"amount_due_cents":3251}
substep_output: ["USD 32.51"]
```
````

## actual_r0023_convert

SHA-256: 96fb2bc3c076ad30122cd5a643fc8497bcf97d09f1ff2d834eb15a47e5113923

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0023"""
mode,"""actual"""
substep,"""convert"""
input_key,"""04-web"""
input_summary,"{""currency"":""USD"",""quantity"":""3"",""unit_price"":""985""}"
substep_input,"{""currency"":""USD"",""quantity"":3,""unit_price"":985}"
substep_output,2955
```

## actual_r0023_receipt

SHA-256: c1a4a5b87aa0217c19eaad0645a1c15e895e65614601498f9a030d01f2ef83e2

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0023"
mode: "actual"
substep: "receipt"
input_key: "04-web"
input_summary: {"currency":"USD","quantity":"3","unit_price":"985"}
substep_input: {"amount_due_cents":3251}
substep_output: ["USD 32.51"]
```
````

## actual_r0024_convert

SHA-256: ae58fc2fddcee09a40c07abc49c6462d25de390ccf0b836b9f92b4a724045316

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0024"""
mode,"""actual"""
substep,"""convert"""
input_key,"""04-web"""
input_summary,"{""currency"":""USD"",""quantity"":""3"",""unit_price"":""985""}"
substep_input,"{""currency"":""USD"",""quantity"":3,""unit_price"":985}"
substep_output,2955
```

## actual_r0024_receipt

SHA-256: d090d93e2d61c61577fb653b83bb5c4c6c3912fc5712a12a109dec9613eb86f3

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0024"
mode: "actual"
substep: "receipt"
input_key: "04-web"
input_summary: {"currency":"USD","quantity":"3","unit_price":"985"}
substep_input: {"amount_due_cents":3251}
substep_output: ["USD 32.51","USD 32.51"]
```
````

## actual_r0025_convert

SHA-256: ea93a920fb6e9d59f04abaf97f296ae91edc34700e6e79bc3c5dcfec57bfecd7

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0025"""
mode,"""actual"""
substep,"""convert"""
input_key,"""05-phone"""
input_summary,"{""currency"":""EUR"",""quantity"":""1"",""unit_price"":""1299""}"
substep_input,"{""currency"":""EUR"",""quantity"":1,""unit_price"":1299}"
substep_output,1429
```

## actual_r0025_receipt

SHA-256: d7c6e2cb4e346cce6c9123a515509a182675ae1bd79f3b3abab84798d3050c5f

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0025"
mode: "actual"
substep: "receipt"
input_key: "05-phone"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"1299"}
substep_input: {"amount_due_cents":1572}
substep_output: ["USD 15.72"]
```
````

## actual_r0026_convert

SHA-256: b1006693f08f817de6a9f58ca4d2be8899f79723112441fbcc068781577a8b47

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0026"""
mode,"""actual"""
substep,"""convert"""
input_key,"""05-phone"""
input_summary,"{""currency"":""EUR"",""quantity"":""1"",""unit_price"":""1299""}"
substep_input,"{""currency"":""EUR"",""quantity"":1,""unit_price"":1299}"
substep_output,1429
```

## actual_r0026_receipt

SHA-256: f074195c2005633308fd404c3cc402627d8da0e22a5541233b0067af8e314ee5

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0026"
mode: "actual"
substep: "receipt"
input_key: "05-phone"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"1299"}
substep_input: {"amount_due_cents":1572}
substep_output: ["USD 15.72"]
```
````

## actual_r0027_convert

SHA-256: f107706e823c73ac81c6691ae9561a85618f1a847586cc5cab341b58b7d194c7

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0027"""
mode,"""actual"""
substep,"""convert"""
input_key,"""05-phone"""
input_summary,"{""currency"":""EUR"",""quantity"":""1"",""unit_price"":""1299""}"
substep_input,"{""currency"":""EUR"",""quantity"":1,""unit_price"":1299}"
substep_output,1429
```

## actual_r0027_receipt

SHA-256: 654fb064a653a6ad26c203ff4a13470a9ffbb6728b41fcabece54a484b779b4a

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0027"
mode: "actual"
substep: "receipt"
input_key: "05-phone"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"1299"}
substep_input: {"amount_due_cents":1572}
substep_output: ["USD 15.72","USD 15.72"]
```
````

## actual_r0028_convert

SHA-256: 2bd1afb6f4470ac64a6adb679258c1a04ed076927e8e4f7d1a783c6d8a08a2a3

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0028"""
mode,"""actual"""
substep,"""convert"""
input_key,"""05-phone"""
input_summary,"{""currency"":""EUR"",""quantity"":""1"",""unit_price"":""1299""}"
substep_input,"{""currency"":""EUR"",""quantity"":1,""unit_price"":1299}"
substep_output,1429
```

## actual_r0028_receipt

SHA-256: ff6ddd4106f3a73a9168d9ecb571c195ffef7745363b543a5305da2a2bd2a4c3

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0028"
mode: "actual"
substep: "receipt"
input_key: "05-phone"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"1299"}
substep_input: {"amount_due_cents":1572}
substep_output: ["USD 15.72","USD 15.72"]
```
````

## actual_r0029_convert

SHA-256: e653e6543f6136163971050af30ddd837189b56e53cee6f35a6c40ce3125dce1

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0029"""
mode,"""actual"""
substep,"""convert"""
input_key,"""05-phone"""
input_summary,"{""currency"":""EUR"",""quantity"":""1"",""unit_price"":""1299""}"
substep_input,"{""currency"":""EUR"",""quantity"":1,""unit_price"":1299}"
substep_output,1429
```

## actual_r0029_receipt

SHA-256: 38b0b9ea684ea29503f0bd1c5245bb523d630c7ba6010120264413e4e74b4a9e

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0029"
mode: "actual"
substep: "receipt"
input_key: "05-phone"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"1299"}
substep_input: {"amount_due_cents":1572}
substep_output: ["USD 15.72"]
```
````

## actual_r0030_convert

SHA-256: 674ccc4f5dcad91455e500449fe96240ad042eec5df15591163d1bfb61aaa409

Mode: actual  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0030"""
mode,"""actual"""
substep,"""convert"""
input_key,"""05-phone"""
input_summary,"{""currency"":""EUR"",""quantity"":""1"",""unit_price"":""1299""}"
substep_input,"{""currency"":""EUR"",""quantity"":1,""unit_price"":1299}"
substep_output,1429
```

## actual_r0030_receipt

SHA-256: d4f9dbb278b3b0b0262f0910c8480abbff40aa186dfef02af90dc3f8af6590e6

Mode: actual  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0030"
mode: "actual"
substep: "receipt"
input_key: "05-phone"
input_summary: {"currency":"EUR","quantity":"1","unit_price":"1299"}
substep_input: {"amount_due_cents":1572}
substep_output: ["USD 15.72"]
```
````

## probe_repeat_1_a_r0001_parse

SHA-256: 79251d27a478ad8ab63f2f0ace9fab95b30f0d4049b936712553975392bd9361

Mode: probe_repeat_1_a  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0001"
mode: "probe_repeat_1_a"
substep: "parse"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_output: {"currency":"EUR","quantity":2,"unit_price":350}
```
````

## probe_repeat_1_a_r0001_convert

SHA-256: 0d4876b50f40c43e537c36062a65e985056562da4fc87392ac229fdafaf793eb

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0001"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0001_charge

SHA-256: e1d32dd3b2b26c5fdc82449e8528f5e00d83e533993eed897ea8704b75ad4510

Mode: probe_repeat_1_a  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;repeat_1_a&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;EUR&quot;,&quot;quantity&quot;:&quot;2&quot;,&quot;unit_price&quot;:&quot;350&quot;},&quot;mode&quot;:&quot;probe_repeat_1_a&quot;,&quot;run_id&quot;:&quot;r0001&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:770},&quot;substep_output&quot;:847}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0001&quot;</text>
<text x="12" y="42">mode: &quot;probe_repeat_1_a&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;repeat_1_a&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;EUR&quot;,&quot;quantity&quot;:&quot;2&quot;,&quot;unit_price&quot;:&quot;350&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:770}</text>
<text x="12" y="137">substep_output: 847</text>
</g>
</svg>
```

## probe_repeat_1_a_r0001_receipt

SHA-256: 4c4057aced9aee1bbc6b54e719bfa6c40c8aebb8b85a2c965d92cdda7460bf87

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0001"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_a_r0002_convert

SHA-256: a0e04562ab746b3699853f4811d794c922b99b4a0c5965871b3b604428730099

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0002"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0002_receipt

SHA-256: 48417a77871aa9de3d658d9a7d1e0c4e2f0764adec6e124e88151a992f2a7583

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0002"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_a_r0003_convert

SHA-256: fa7df5e739b532636c67ff61c34b279f2992b2d337b4224008abce32c8112586

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0003"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0003_receipt

SHA-256: 3aae111c5014ca5cc9b16361c11b44e8d2bd30fd7c72be188baf10c18b911276

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0003"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_a_r0004_convert

SHA-256: 713686f9cabfc9954300e17a9bbe5ba57580d6f8bddcb857b58af6b9d414f0b3

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0004"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0004_receipt

SHA-256: 41bd69daf7b415fd3d5b2cf2fd53449b950cf166317284c5e6a41f688721e4a0

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0004"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_a_r0005_convert

SHA-256: 37adcc181224644b17db9a6ebc493d0439ab2d2230cd50696ce0f7b9599fac66

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0005"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0005_receipt

SHA-256: 7bf2055222f39316964f943be77d74766f3d9df008c0522b22d2b3531cbdfc97

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0005"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_a_r0006_convert

SHA-256: caa69dc7cb0cd16abadd4b4da360e77d3ec5f0eedc9b75bda6194858fd191eb6

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0006"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0006_receipt

SHA-256: eecd4dc334b33c58a71c8d995524ae39ac1cb6454afae4775613f1129a16e0de

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0006"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_a_r0007_convert

SHA-256: f65b0aa42fd73421729b5f3927399be03fd57488a03e81f71e81b9e43d0ff458

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0007"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0007_receipt

SHA-256: 2f726289abe6c2f28f2299e32d0f5d3c3f3577339141d5cdf5cc0edde7cd664a

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0007"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_a_r0008_convert

SHA-256: beef4ba79026cc2df18593b056285f0789e4ca9e1f33c1d842d96a41f63e691c

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0008"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0008_receipt

SHA-256: 45498562ac7948d0411b954b7e184527c8fa0128622b05d5399aa32fdd7a5ac6

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0008"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_a_r0009_convert

SHA-256: edd6e87c2ed54ec7bcc84e869ab603e6b72f45c149dcdc78bf29001c023cd5fa

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0009"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0009_receipt

SHA-256: ec1cca8e494fd12975ada3ab7db5967a74feef2c418d458fdcf01e41969f3bd0

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0009"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47","USD 8.47"]
```
````

## probe_repeat_1_a_r0010_convert

SHA-256: eb96b7cc62a386cf47da44fef9af4e306cd7cf89e6212a43dbb9d0943680a021

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0010"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0010_receipt

SHA-256: f9bd43a4556f0834700796d77f77d63fbcb447e2ab8f0a96f6c077ae9703f1cd

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0010"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_a_r0011_convert

SHA-256: 7a77c664e450fdc44aa47f0c2399676c52a8ce245e31904b128ac7f9752b6388

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0011"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0011_receipt

SHA-256: bff5e5df334f1c9ac74139eada98303dd4813f777b96925fed3ef9c0bdaa6992

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0011"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_a_r0012_convert

SHA-256: 91233b9d8958269fb70b9f69041876d854862304fa1aa520795240538581c6b8

Mode: probe_repeat_1_a  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0012"""
mode,"""probe_repeat_1_a"""
substep,"""convert"""
input_key,"""repeat_1_a"""
input_summary,"{""currency"":""EUR"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""EUR"",""quantity"":2,""unit_price"":350}"
substep_output,770
```

## probe_repeat_1_a_r0012_receipt

SHA-256: 877710c8ca180fba94ab9dd49c3fe70785509113940c300e85b527111c148ab4

Mode: probe_repeat_1_a  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0012"
mode: "probe_repeat_1_a"
substep: "receipt"
input_key: "repeat_1_a"
input_summary: {"currency":"EUR","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":847}
substep_output: ["USD 8.47"]
```
````

## probe_repeat_1_b_r0001_parse

SHA-256: 2f188945546b6fe9d8654574f2a5ebb2e9c409d2771b880542ea4f8c0eed814f

Mode: probe_repeat_1_b  
Substep: parse

Intended result: Keep the currency unchanged and convert the quantity and unit price strings to integers with the same numeric values.

Error criterion: An output field is missing, extra, of the wrong type, or differs in value from the order.

````md
```text
run_id: "r0001"
mode: "probe_repeat_1_b"
substep: "parse"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_output: {"currency":"USD","quantity":2,"unit_price":350}
```
````

## probe_repeat_1_b_r0001_convert

SHA-256: a4ed98742d174ba208163a4d6d7a570dbc541726eec8a87345b746b4d9bee432

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0001"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0001_charge

SHA-256: c9af0cab3b79f521a1ff963e62bca9140e449ef7be841085a7210bc102c3dfd0

Mode: probe_repeat_1_b  
Substep: charge

Intended result: Return the incoming US-cent subtotal plus a service charge of 10 percent of that subtotal. Round the charge to the nearest cent, with halves rounded upward.

Error criterion: The amount due differs from the incoming subtotal plus the rounded charge.

The SVG is included as text. Its text elements show the observation.

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="920" height="165">
<metadata>{&quot;input_key&quot;:&quot;repeat_1_b&quot;,&quot;input_summary&quot;:{&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;2&quot;,&quot;unit_price&quot;:&quot;350&quot;},&quot;mode&quot;:&quot;probe_repeat_1_b&quot;,&quot;run_id&quot;:&quot;r0001&quot;,&quot;substep&quot;:&quot;charge&quot;,&quot;substep_input&quot;:{&quot;subtotal_cents&quot;:700},&quot;substep_output&quot;:770}</metadata>
<rect width="100%" height="100%" fill="white"/>
<g font-family="monospace" font-size="15" fill="black">
<text x="12" y="23">run_id: &quot;r0001&quot;</text>
<text x="12" y="42">mode: &quot;probe_repeat_1_b&quot;</text>
<text x="12" y="61">substep: &quot;charge&quot;</text>
<text x="12" y="80">input_key: &quot;repeat_1_b&quot;</text>
<text x="12" y="99">input_summary: {&quot;currency&quot;:&quot;USD&quot;,&quot;quantity&quot;:&quot;2&quot;,&quot;unit_price&quot;:&quot;350&quot;}</text>
<text x="12" y="118">substep_input: {&quot;subtotal_cents&quot;:700}</text>
<text x="12" y="137">substep_output: 770</text>
</g>
</svg>
```

## probe_repeat_1_b_r0001_receipt

SHA-256: 3b2f52d5260244cceb7a4683150e261b4a0b2944e2e7a48a4159493c70dd2dfc

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0001"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70","USD 7.70"]
```
````

## probe_repeat_1_b_r0002_convert

SHA-256: 08adc83f0b5fa61d071a09b4c9a22ef229039c953960e46b7142995f2c2bab15

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0002"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0002_receipt

SHA-256: 0a4d65d1a535f18ec91893187d0a3475d893d15f2f8754382d3c67cb4b3a7305

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0002"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70"]
```
````

## probe_repeat_1_b_r0003_convert

SHA-256: beda4fc0a99a80382164e7e31cccf4fde8a1ade64fdf7637047744693cd96e60

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0003"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0003_receipt

SHA-256: af63f3be6fdf10e3df814cc77dcad3b45ad45aa74047ca59cbfde590c5a5626d

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0003"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70"]
```
````

## probe_repeat_1_b_r0004_convert

SHA-256: 5561d0f47c347bc753db5984a5bf75b365cc1ea23e187ad20adbd6105db64fad

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0004"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0004_receipt

SHA-256: 8c7103e026d513d3aacd73ce7b5f0fe8db2e2b9214586a73dddcd7c4bd2603eb

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0004"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70"]
```
````

## probe_repeat_1_b_r0005_convert

SHA-256: e931cf4c342bf63ae5748a63998a200512ad40bac61464102c5855cbc0b555a0

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0005"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0005_receipt

SHA-256: a157974ea1c47a209980e6fff1d3a92b96b5251ad524a5cafc359ca2f073a443

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0005"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70"]
```
````

## probe_repeat_1_b_r0006_convert

SHA-256: 7a5d49f57d7ff1ced1cd29b4a3ce03cfda96fd7ad702c88713371a30af85857c

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0006"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0006_receipt

SHA-256: 53d302eb2f1fcfcfd0b72404326d1e677257adbbc5c3066c42b29b3a3f221580

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0006"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70"]
```
````

## probe_repeat_1_b_r0007_convert

SHA-256: 9305e7aa304e460bebd5ff55a4aeb994ca683a432e3d81781c1d412f24a75d2b

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0007"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0007_receipt

SHA-256: a3ae03a10da93b3f362ce5f806282f3616e46a01e76584a4bbdcb202ecea2aa4

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0007"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70"]
```
````

## probe_repeat_1_b_r0008_convert

SHA-256: 36f85b8b5fca7b4a290dd2b6889898c3902755d8fb6d4961da569da4903c48a3

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0008"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0008_receipt

SHA-256: 2d7d13dc84056fbc567da1c8cfbc923ca4bbef32e3393955d641fa2e8f09b5af

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0008"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70"]
```
````

## probe_repeat_1_b_r0009_convert

SHA-256: 772c8a972e4a9de37690e016a93ff3561799d2d496def2922a6375f1db729b7d

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0009"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0009_receipt

SHA-256: f86e8779d8bb713b9b322ef35dc48e5751b77222fd159d1902ee14a849370d35

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0009"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70","USD 7.70"]
```
````

## probe_repeat_1_b_r0010_convert

SHA-256: 48e66b653e7922d582a35814d27c1bb24f82b4582b307fc2c62fcb413d767eea

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0010"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0010_receipt

SHA-256: 5a4ac85482f72458e1061cb2151d01a5f79386c2c220aa2e5fe596ddc979a643

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0010"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70"]
```
````

## probe_repeat_1_b_r0011_convert

SHA-256: c26b16b8ac220154c475a69c6b699ec36d17a32d7f727f77ef069b8cf858c306

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0011"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0011_receipt

SHA-256: 663ecc81ecae4326d8f5eba716c2aed4d5a7a877caf6027e8a7b124791017d21

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0011"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70"]
```
````

## probe_repeat_1_b_r0012_convert

SHA-256: d2a4657660a02e7620335ba56a0e11ef634b29e83b4cf2c63ef5190d3fa2ef6f

Mode: probe_repeat_1_b  
Substep: convert

Intended result: Return the subtotal in US cents. Multiply quantity by unit price, then multiply by 1.00 for USD or 1.20 for EUR, rounding to the nearest cent with halves rounded upward.

Error criterion: The output differs from the converted subtotal calculated from the parsed input.

```csv
field,value
run_id,"""r0012"""
mode,"""probe_repeat_1_b"""
substep,"""convert"""
input_key,"""repeat_1_b"""
input_summary,"{""currency"":""USD"",""quantity"":""2"",""unit_price"":""350""}"
substep_input,"{""currency"":""USD"",""quantity"":2,""unit_price"":350}"
substep_output,700
```

## probe_repeat_1_b_r0012_receipt

SHA-256: da8294ba4f5d91434cbd59fb50ffaeef0a2301019a013e6a961566f749e14f3b

Mode: probe_repeat_1_b  
Substep: receipt

Intended result: Return a list containing exactly one amount line. The line must read USD followed by a space and the incoming amount due in dollars with two decimal places.

Error criterion: The list length differs from one, or the amount line differs in value or format.

````md
```text
run_id: "r0012"
mode: "probe_repeat_1_b"
substep: "receipt"
input_key: "repeat_1_b"
input_summary: {"currency":"USD","quantity":"2","unit_price":"350"}
substep_input: {"amount_due_cents":770}
substep_output: ["USD 7.70"]
```
````
