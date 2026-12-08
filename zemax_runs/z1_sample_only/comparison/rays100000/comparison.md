# Z1 comparison, set `rays100000`: Zemax NSC against RayCrafter Stage A

**VERDICT: PASS.** 42 grid points compared of 42 expected, 0 failed.


RayCrafter commit `fad9b4a11a`, 8 replicates of the Zemax photon count (seeds 0 up). Tolerance, decided (log.md): fractions 4 x combined SE with a floor of 0.5 points of emitted; distributions KS distance D at the same tail probability with a floor of 0.02.

## Fractions of the emitted power

| point | quantity | Zemax | RayCrafter | difference | sigma | tolerance | verdict |
|---|---|---|---|---|---|---|---|
| fresnel, l_s 48.95 um, depth 0 um | escape fraction | 0.9027 +- 0.0009 | 0.9020 +- 0.0003 | -0.0007 | 0.8 | 0.0050 (floor) | pass |
| fresnel, l_s 48.95 um, depth 0 um | inside NA 0.95 cone | 0.3634 +- 0.0014 | 0.3649 +- 0.0005 | +0.0015 | 1.0 | 0.0061 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 0 um | OFA, in focus (O4.4 mm at front vertex) | 0.3023 +- 0.0014 | 0.3030 +- 0.0005 | +0.0007 | 0.4 | 0.0059 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 0 um | OFA, variant: patent WD behind coverslip | 0.2899 +- 0.0014 | 0.2905 +- 0.0005 | +0.0005 | 0.4 | 0.0058 (sigma) | variant, pass |
| fresnel, l_s 48.95 um, depth 100 um | escape fraction | 0.8732 +- 0.0010 | 0.8737 +- 0.0004 | +0.0004 | 0.4 | 0.0050 (floor) | pass |
| fresnel, l_s 48.95 um, depth 100 um | inside NA 0.95 cone | 0.4404 +- 0.0015 | 0.4369 +- 0.0006 | -0.0035 | 2.2 | 0.0065 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 100 um | OFA, in focus (O4.4 mm at front vertex) | 0.3627 +- 0.0015 | 0.3599 +- 0.0005 | -0.0027 | 1.7 | 0.0063 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 100 um | OFA, variant: patent WD behind coverslip | 0.3485 +- 0.0015 | 0.3455 +- 0.0005 | -0.0030 | 1.9 | 0.0063 (sigma) | variant, pass |
| fresnel, l_s 48.95 um, depth 200 um | escape fraction | 0.8507 +- 0.0011 | 0.8497 +- 0.0004 | -0.0010 | 0.9 | 0.0050 (floor) | pass |
| fresnel, l_s 48.95 um, depth 200 um | inside NA 0.95 cone | 0.4664 +- 0.0015 | 0.4653 +- 0.0006 | -0.0011 | 0.7 | 0.0066 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 200 um | OFA, in focus (O4.4 mm at front vertex) | 0.3797 +- 0.0015 | 0.3804 +- 0.0005 | +0.0007 | 0.5 | 0.0064 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 200 um | OFA, variant: patent WD behind coverslip | 0.3658 +- 0.0015 | 0.3664 +- 0.0005 | +0.0006 | 0.4 | 0.0064 (sigma) | variant, pass |
| fresnel, l_s 48.95 um, depth 400 um | escape fraction | 0.8036 +- 0.0012 | 0.8042 +- 0.0004 | +0.0006 | 0.4 | 0.0053 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 400 um | inside NA 0.95 cone | 0.4699 +- 0.0015 | 0.4704 +- 0.0006 | +0.0005 | 0.3 | 0.0066 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 400 um | OFA, in focus (O4.4 mm at front vertex) | 0.3839 +- 0.0015 | 0.3839 +- 0.0006 | +0.0001 | 0.0 | 0.0066 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 400 um | OFA, variant: patent WD behind coverslip | 0.3711 +- 0.0015 | 0.3711 +- 0.0006 | +0.0000 | 0.0 | 0.0065 (sigma) | variant, pass |
| fresnel, l_s 48.95 um, depth 600 um | escape fraction | 0.7613 +- 0.0013 | 0.7614 +- 0.0005 | +0.0000 | 0.0 | 0.0056 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 600 um | inside NA 0.95 cone | 0.4533 +- 0.0015 | 0.4532 +- 0.0006 | -0.0001 | 0.1 | 0.0066 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 600 um | OFA, in focus (O4.4 mm at front vertex) | 0.3711 +- 0.0015 | 0.3725 +- 0.0005 | +0.0014 | 0.9 | 0.0064 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 600 um | OFA, variant: patent WD behind coverslip | 0.3597 +- 0.0015 | 0.3610 +- 0.0005 | +0.0013 | 0.8 | 0.0063 (sigma) | variant, pass |
| fresnel, l_s 48.95 um, depth 800 um | escape fraction | 0.7204 +- 0.0014 | 0.7196 +- 0.0005 | -0.0008 | 0.5 | 0.0060 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 800 um | inside NA 0.95 cone | 0.4320 +- 0.0015 | 0.4322 +- 0.0008 | +0.0002 | 0.1 | 0.0069 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 800 um | OFA, in focus (O4.4 mm at front vertex) | 0.3586 +- 0.0015 | 0.3588 +- 0.0005 | +0.0001 | 0.1 | 0.0063 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 800 um | OFA, variant: patent WD behind coverslip | 0.3478 +- 0.0015 | 0.3482 +- 0.0005 | +0.0004 | 0.2 | 0.0063 (sigma) | variant, pass |
| fresnel, l_s 48.95 um, depth 1000 um | escape fraction | 0.6797 +- 0.0015 | 0.6784 +- 0.0005 | -0.0013 | 0.9 | 0.0062 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 1000 um | inside NA 0.95 cone | 0.4103 +- 0.0015 | 0.4082 +- 0.0007 | -0.0021 | 1.3 | 0.0067 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 1000 um | OFA, in focus (O4.4 mm at front vertex) | 0.3426 +- 0.0015 | 0.3419 +- 0.0005 | -0.0006 | 0.4 | 0.0063 (sigma) | pass |
| fresnel, l_s 48.95 um, depth 1000 um | OFA, variant: patent WD behind coverslip | 0.3333 +- 0.0015 | 0.3325 +- 0.0005 | -0.0008 | 0.5 | 0.0062 (sigma) | variant, pass |
| fresnel, l_s 73.43 um, depth 0 um | escape fraction | 0.8628 +- 0.0010 | 0.8611 +- 0.0004 | -0.0016 | 1.5 | 0.0050 (floor) | pass |
| fresnel, l_s 73.43 um, depth 0 um | inside NA 0.95 cone | 0.3419 +- 0.0014 | 0.3407 +- 0.0005 | -0.0012 | 0.8 | 0.0060 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 0 um | OFA, in focus (O4.4 mm at front vertex) | 0.2678 +- 0.0013 | 0.2681 +- 0.0005 | +0.0002 | 0.2 | 0.0057 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 0 um | OFA, variant: patent WD behind coverslip | 0.2567 +- 0.0013 | 0.2569 +- 0.0005 | +0.0002 | 0.2 | 0.0057 (sigma) | variant, pass |
| fresnel, l_s 73.43 um, depth 100 um | escape fraction | 0.8306 +- 0.0011 | 0.8331 +- 0.0004 | +0.0025 | 2.0 | 0.0050 (floor) | pass |
| fresnel, l_s 73.43 um, depth 100 um | inside NA 0.95 cone | 0.3910 +- 0.0015 | 0.3921 +- 0.0005 | +0.0011 | 0.7 | 0.0064 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 100 um | OFA, in focus (O4.4 mm at front vertex) | 0.3068 +- 0.0014 | 0.3056 +- 0.0005 | -0.0013 | 0.8 | 0.0061 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 100 um | OFA, variant: patent WD behind coverslip | 0.2947 +- 0.0014 | 0.2935 +- 0.0005 | -0.0012 | 0.8 | 0.0060 (sigma) | variant, pass |
| fresnel, l_s 73.43 um, depth 200 um | escape fraction | 0.8067 +- 0.0012 | 0.8086 +- 0.0004 | +0.0019 | 1.5 | 0.0052 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 200 um | inside NA 0.95 cone | 0.4163 +- 0.0015 | 0.4163 +- 0.0008 | -0.0001 | 0.0 | 0.0069 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 200 um | OFA, in focus (O4.4 mm at front vertex) | 0.3219 +- 0.0015 | 0.3216 +- 0.0005 | -0.0003 | 0.2 | 0.0062 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 200 um | OFA, variant: patent WD behind coverslip | 0.3105 +- 0.0014 | 0.3091 +- 0.0005 | -0.0014 | 0.9 | 0.0061 (sigma) | variant, pass |
| fresnel, l_s 73.43 um, depth 400 um | escape fraction | 0.7641 +- 0.0013 | 0.7648 +- 0.0006 | +0.0007 | 0.5 | 0.0058 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 400 um | inside NA 0.95 cone | 0.4316 +- 0.0015 | 0.4310 +- 0.0008 | -0.0006 | 0.4 | 0.0070 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 400 um | OFA, in focus (O4.4 mm at front vertex) | 0.3305 +- 0.0015 | 0.3290 +- 0.0006 | -0.0015 | 1.0 | 0.0064 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 400 um | OFA, variant: patent WD behind coverslip | 0.3190 +- 0.0015 | 0.3175 +- 0.0006 | -0.0016 | 1.0 | 0.0063 (sigma) | variant, pass |
| fresnel, l_s 73.43 um, depth 600 um | escape fraction | 0.7246 +- 0.0014 | 0.7240 +- 0.0005 | -0.0005 | 0.4 | 0.0059 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 600 um | inside NA 0.95 cone | 0.4228 +- 0.0015 | 0.4224 +- 0.0006 | -0.0004 | 0.3 | 0.0065 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 600 um | OFA, in focus (O4.4 mm at front vertex) | 0.3243 +- 0.0015 | 0.3244 +- 0.0005 | +0.0001 | 0.0 | 0.0062 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 600 um | OFA, variant: patent WD behind coverslip | 0.3142 +- 0.0014 | 0.3139 +- 0.0005 | -0.0003 | 0.2 | 0.0062 (sigma) | variant, pass |
| fresnel, l_s 73.43 um, depth 800 um | escape fraction | 0.6834 +- 0.0014 | 0.6855 +- 0.0005 | +0.0021 | 1.4 | 0.0062 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 800 um | inside NA 0.95 cone | 0.4057 +- 0.0015 | 0.4074 +- 0.0005 | +0.0017 | 1.0 | 0.0065 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 800 um | OFA, in focus (O4.4 mm at front vertex) | 0.3147 +- 0.0014 | 0.3154 +- 0.0005 | +0.0007 | 0.4 | 0.0062 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 800 um | OFA, variant: patent WD behind coverslip | 0.3050 +- 0.0014 | 0.3057 +- 0.0005 | +0.0007 | 0.5 | 0.0061 (sigma) | variant, pass |
| fresnel, l_s 73.43 um, depth 1000 um | escape fraction | 0.6461 +- 0.0015 | 0.6472 +- 0.0007 | +0.0011 | 0.7 | 0.0066 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 1000 um | inside NA 0.95 cone | 0.3875 +- 0.0015 | 0.3882 +- 0.0007 | +0.0006 | 0.4 | 0.0067 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 1000 um | OFA, in focus (O4.4 mm at front vertex) | 0.3043 +- 0.0014 | 0.3041 +- 0.0005 | -0.0001 | 0.1 | 0.0061 (sigma) | pass |
| fresnel, l_s 73.43 um, depth 1000 um | OFA, variant: patent WD behind coverslip | 0.2954 +- 0.0014 | 0.2952 +- 0.0005 | -0.0001 | 0.1 | 0.0060 (sigma) | variant, pass |
| fresnel, l_s 97.9 um, depth 0 um | escape fraction | 0.8245 +- 0.0011 | 0.8260 +- 0.0004 | +0.0015 | 1.3 | 0.0050 (floor) | pass |
| fresnel, l_s 97.9 um, depth 0 um | inside NA 0.95 cone | 0.3211 +- 0.0014 | 0.3208 +- 0.0005 | -0.0002 | 0.1 | 0.0060 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 0 um | OFA, in focus (O4.4 mm at front vertex) | 0.2454 +- 0.0013 | 0.2456 +- 0.0005 | +0.0002 | 0.1 | 0.0056 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 0 um | OFA, variant: patent WD behind coverslip | 0.2353 +- 0.0013 | 0.2354 +- 0.0005 | +0.0001 | 0.1 | 0.0055 (sigma) | variant, pass |
| fresnel, l_s 97.9 um, depth 100 um | escape fraction | 0.7974 +- 0.0012 | 0.7974 +- 0.0007 | +0.0000 | 0.0 | 0.0056 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 100 um | inside NA 0.95 cone | 0.3571 +- 0.0015 | 0.3579 +- 0.0006 | +0.0008 | 0.5 | 0.0064 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 100 um | OFA, in focus (O4.4 mm at front vertex) | 0.2711 +- 0.0014 | 0.2718 +- 0.0005 | +0.0008 | 0.5 | 0.0059 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 100 um | OFA, variant: patent WD behind coverslip | 0.2602 +- 0.0014 | 0.2607 +- 0.0005 | +0.0005 | 0.4 | 0.0058 (sigma) | variant, pass |
| fresnel, l_s 97.9 um, depth 200 um | escape fraction | 0.7752 +- 0.0013 | 0.7736 +- 0.0005 | -0.0016 | 1.2 | 0.0054 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 200 um | inside NA 0.95 cone | 0.3784 +- 0.0015 | 0.3787 +- 0.0006 | +0.0003 | 0.2 | 0.0064 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 200 um | OFA, in focus (O4.4 mm at front vertex) | 0.2833 +- 0.0014 | 0.2847 +- 0.0005 | +0.0014 | 0.9 | 0.0060 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 200 um | OFA, variant: patent WD behind coverslip | 0.2725 +- 0.0014 | 0.2733 +- 0.0005 | +0.0007 | 0.5 | 0.0059 (sigma) | variant, pass |
| fresnel, l_s 97.9 um, depth 400 um | escape fraction | 0.7304 +- 0.0014 | 0.7306 +- 0.0005 | +0.0002 | 0.1 | 0.0058 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 400 um | inside NA 0.95 cone | 0.3957 +- 0.0015 | 0.3960 +- 0.0005 | +0.0003 | 0.2 | 0.0065 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 400 um | OFA, in focus (O4.4 mm at front vertex) | 0.2916 +- 0.0014 | 0.2928 +- 0.0006 | +0.0012 | 0.8 | 0.0062 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 400 um | OFA, variant: patent WD behind coverslip | 0.2804 +- 0.0014 | 0.2821 +- 0.0006 | +0.0017 | 1.1 | 0.0060 (sigma) | variant, pass |
| fresnel, l_s 97.9 um, depth 600 um | escape fraction | 0.6906 +- 0.0014 | 0.6913 +- 0.0005 | +0.0006 | 0.4 | 0.0061 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 600 um | inside NA 0.95 cone | 0.3907 +- 0.0015 | 0.3933 +- 0.0005 | +0.0026 | 1.6 | 0.0064 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 600 um | OFA, in focus (O4.4 mm at front vertex) | 0.2870 +- 0.0014 | 0.2902 +- 0.0005 | +0.0032 | 2.1 | 0.0060 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 600 um | OFA, variant: patent WD behind coverslip | 0.2775 +- 0.0014 | 0.2804 +- 0.0005 | +0.0029 | 1.9 | 0.0059 (sigma) | variant, pass |
| fresnel, l_s 97.9 um, depth 800 um | escape fraction | 0.6535 +- 0.0015 | 0.6536 +- 0.0006 | +0.0001 | 0.1 | 0.0063 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 800 um | inside NA 0.95 cone | 0.3829 +- 0.0015 | 0.3816 +- 0.0005 | -0.0012 | 0.8 | 0.0064 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 800 um | OFA, in focus (O4.4 mm at front vertex) | 0.2836 +- 0.0014 | 0.2824 +- 0.0005 | -0.0012 | 0.8 | 0.0060 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 800 um | OFA, variant: patent WD behind coverslip | 0.2739 +- 0.0014 | 0.2732 +- 0.0005 | -0.0007 | 0.5 | 0.0059 (sigma) | variant, pass |
| fresnel, l_s 97.9 um, depth 1000 um | escape fraction | 0.6167 +- 0.0015 | 0.6177 +- 0.0006 | +0.0010 | 0.6 | 0.0065 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 1000 um | inside NA 0.95 cone | 0.3663 +- 0.0015 | 0.3665 +- 0.0008 | +0.0002 | 0.1 | 0.0067 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 1000 um | OFA, in focus (O4.4 mm at front vertex) | 0.2726 +- 0.0014 | 0.2750 +- 0.0005 | +0.0024 | 1.6 | 0.0059 (sigma) | pass |
| fresnel, l_s 97.9 um, depth 1000 um | OFA, variant: patent WD behind coverslip | 0.2642 +- 0.0014 | 0.2665 +- 0.0005 | +0.0022 | 1.5 | 0.0059 (sigma) | variant, pass |
| no_fresnel, l_s 48.95 um, depth 0 um | escape fraction | 0.9166 +- 0.0009 | 0.9176 +- 0.0003 | +0.0010 | 1.1 | 0.0050 (floor) | pass |
| no_fresnel, l_s 48.95 um, depth 0 um | inside NA 0.95 cone | 0.3310 +- 0.0015 | 0.3311 +- 0.0005 | +0.0001 | 0.1 | 0.0063 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 0 um | OFA, in focus (O4.4 mm at front vertex) | 0.2811 +- 0.0014 | 0.2822 +- 0.0005 | +0.0011 | 0.8 | 0.0060 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 0 um | OFA, variant: patent WD behind coverslip | 0.2690 +- 0.0014 | 0.2705 +- 0.0005 | +0.0015 | 1.0 | 0.0060 (sigma) | variant, pass |
| no_fresnel, l_s 48.95 um, depth 100 um | escape fraction | 0.8797 +- 0.0010 | 0.8806 +- 0.0005 | +0.0009 | 0.8 | 0.0050 (floor) | pass |
| no_fresnel, l_s 48.95 um, depth 100 um | inside NA 0.95 cone | 0.4260 +- 0.0016 | 0.4258 +- 0.0006 | -0.0002 | 0.1 | 0.0066 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 100 um | OFA, in focus (O4.4 mm at front vertex) | 0.3528 +- 0.0015 | 0.3541 +- 0.0007 | +0.0013 | 0.8 | 0.0066 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 100 um | OFA, variant: patent WD behind coverslip | 0.3394 +- 0.0015 | 0.3402 +- 0.0005 | +0.0008 | 0.5 | 0.0064 (sigma) | variant, pass |
| no_fresnel, l_s 48.95 um, depth 200 um | escape fraction | 0.8543 +- 0.0011 | 0.8559 +- 0.0004 | +0.0016 | 1.3 | 0.0050 (floor) | pass |
| no_fresnel, l_s 48.95 um, depth 200 um | inside NA 0.95 cone | 0.4542 +- 0.0016 | 0.4568 +- 0.0006 | +0.0026 | 1.5 | 0.0067 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 200 um | OFA, in focus (O4.4 mm at front vertex) | 0.3741 +- 0.0015 | 0.3764 +- 0.0006 | +0.0023 | 1.4 | 0.0066 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 200 um | OFA, variant: patent WD behind coverslip | 0.3601 +- 0.0015 | 0.3624 +- 0.0006 | +0.0024 | 1.5 | 0.0065 (sigma) | variant, pass |
| no_fresnel, l_s 48.95 um, depth 400 um | escape fraction | 0.8096 +- 0.0012 | 0.8106 +- 0.0006 | +0.0010 | 0.7 | 0.0055 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 400 um | inside NA 0.95 cone | 0.4626 +- 0.0016 | 0.4640 +- 0.0007 | +0.0014 | 0.8 | 0.0069 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 400 um | OFA, in focus (O4.4 mm at front vertex) | 0.3790 +- 0.0015 | 0.3815 +- 0.0007 | +0.0024 | 1.4 | 0.0067 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 400 um | OFA, variant: patent WD behind coverslip | 0.3664 +- 0.0015 | 0.3688 +- 0.0007 | +0.0024 | 1.4 | 0.0067 (sigma) | variant, pass |
| no_fresnel, l_s 48.95 um, depth 600 um | escape fraction | 0.7655 +- 0.0013 | 0.7670 +- 0.0005 | +0.0015 | 1.1 | 0.0057 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 600 um | inside NA 0.95 cone | 0.4478 +- 0.0016 | 0.4471 +- 0.0006 | -0.0008 | 0.5 | 0.0067 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 600 um | OFA, in focus (O4.4 mm at front vertex) | 0.3702 +- 0.0015 | 0.3704 +- 0.0005 | +0.0002 | 0.1 | 0.0065 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 600 um | OFA, variant: patent WD behind coverslip | 0.3588 +- 0.0015 | 0.3588 +- 0.0005 | +0.0000 | 0.0 | 0.0064 (sigma) | variant, pass |
| no_fresnel, l_s 48.95 um, depth 800 um | escape fraction | 0.7237 +- 0.0014 | 0.7251 +- 0.0005 | +0.0014 | 0.9 | 0.0060 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 800 um | inside NA 0.95 cone | 0.4280 +- 0.0016 | 0.4270 +- 0.0006 | -0.0011 | 0.6 | 0.0066 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 800 um | OFA, in focus (O4.4 mm at front vertex) | 0.3570 +- 0.0015 | 0.3579 +- 0.0005 | +0.0008 | 0.5 | 0.0064 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 800 um | OFA, variant: patent WD behind coverslip | 0.3461 +- 0.0015 | 0.3470 +- 0.0005 | +0.0009 | 0.5 | 0.0064 (sigma) | variant, pass |
| no_fresnel, l_s 48.95 um, depth 1000 um | escape fraction | 0.6833 +- 0.0015 | 0.6848 +- 0.0006 | +0.0015 | 0.9 | 0.0063 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 1000 um | inside NA 0.95 cone | 0.4018 +- 0.0016 | 0.4038 +- 0.0005 | +0.0019 | 1.2 | 0.0066 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 1000 um | OFA, in focus (O4.4 mm at front vertex) | 0.3410 +- 0.0015 | 0.3420 +- 0.0005 | +0.0011 | 0.7 | 0.0064 (sigma) | pass |
| no_fresnel, l_s 48.95 um, depth 1000 um | OFA, variant: patent WD behind coverslip | 0.3312 +- 0.0015 | 0.3321 +- 0.0005 | +0.0009 | 0.6 | 0.0063 (sigma) | variant, pass |
| no_fresnel, l_s 73.43 um, depth 0 um | escape fraction | 0.8837 +- 0.0010 | 0.8829 +- 0.0004 | -0.0008 | 0.7 | 0.0050 (floor) | pass |
| no_fresnel, l_s 73.43 um, depth 0 um | inside NA 0.95 cone | 0.3095 +- 0.0015 | 0.3109 +- 0.0005 | +0.0014 | 0.9 | 0.0062 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 0 um | OFA, in focus (O4.4 mm at front vertex) | 0.2524 +- 0.0014 | 0.2529 +- 0.0005 | +0.0005 | 0.4 | 0.0058 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 0 um | OFA, variant: patent WD behind coverslip | 0.2417 +- 0.0014 | 0.2424 +- 0.0005 | +0.0007 | 0.5 | 0.0057 (sigma) | variant, pass |
| no_fresnel, l_s 73.43 um, depth 100 um | escape fraction | 0.8438 +- 0.0011 | 0.8439 +- 0.0004 | +0.0001 | 0.1 | 0.0050 (floor) | pass |
| no_fresnel, l_s 73.43 um, depth 100 um | inside NA 0.95 cone | 0.3799 +- 0.0015 | 0.3804 +- 0.0005 | +0.0005 | 0.3 | 0.0065 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 100 um | OFA, in focus (O4.4 mm at front vertex) | 0.3005 +- 0.0014 | 0.3013 +- 0.0005 | +0.0008 | 0.5 | 0.0062 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 100 um | OFA, variant: patent WD behind coverslip | 0.2888 +- 0.0014 | 0.2892 +- 0.0005 | +0.0004 | 0.3 | 0.0061 (sigma) | variant, pass |
| no_fresnel, l_s 73.43 um, depth 200 um | escape fraction | 0.8173 +- 0.0012 | 0.8187 +- 0.0004 | +0.0014 | 1.1 | 0.0052 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 200 um | inside NA 0.95 cone | 0.4087 +- 0.0016 | 0.4089 +- 0.0005 | +0.0002 | 0.1 | 0.0066 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 200 um | OFA, in focus (O4.4 mm at front vertex) | 0.3172 +- 0.0015 | 0.3193 +- 0.0005 | +0.0021 | 1.3 | 0.0062 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 200 um | OFA, variant: patent WD behind coverslip | 0.3057 +- 0.0015 | 0.3069 +- 0.0005 | +0.0012 | 0.8 | 0.0062 (sigma) | variant, pass |
| no_fresnel, l_s 73.43 um, depth 400 um | escape fraction | 0.7716 +- 0.0013 | 0.7734 +- 0.0006 | +0.0018 | 1.2 | 0.0059 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 400 um | inside NA 0.95 cone | 0.4240 +- 0.0016 | 0.4255 +- 0.0006 | +0.0015 | 0.9 | 0.0066 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 400 um | OFA, in focus (O4.4 mm at front vertex) | 0.3275 +- 0.0015 | 0.3288 +- 0.0005 | +0.0012 | 0.8 | 0.0063 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 400 um | OFA, variant: patent WD behind coverslip | 0.3165 +- 0.0015 | 0.3172 +- 0.0005 | +0.0007 | 0.5 | 0.0062 (sigma) | variant, pass |
| no_fresnel, l_s 73.43 um, depth 600 um | escape fraction | 0.7311 +- 0.0014 | 0.7310 +- 0.0007 | -0.0001 | 0.1 | 0.0062 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 600 um | inside NA 0.95 cone | 0.4188 +- 0.0016 | 0.4173 +- 0.0007 | -0.0015 | 0.9 | 0.0069 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 600 um | OFA, in focus (O4.4 mm at front vertex) | 0.3226 +- 0.0015 | 0.3230 +- 0.0006 | +0.0004 | 0.2 | 0.0064 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 600 um | OFA, variant: patent WD behind coverslip | 0.3120 +- 0.0015 | 0.3120 +- 0.0006 | -0.0000 | 0.0 | 0.0063 (sigma) | variant, pass |
| no_fresnel, l_s 73.43 um, depth 800 um | escape fraction | 0.6912 +- 0.0015 | 0.6916 +- 0.0006 | +0.0004 | 0.3 | 0.0063 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 800 um | inside NA 0.95 cone | 0.4022 +- 0.0016 | 0.4027 +- 0.0008 | +0.0005 | 0.3 | 0.0069 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 800 um | OFA, in focus (O4.4 mm at front vertex) | 0.3148 +- 0.0015 | 0.3148 +- 0.0007 | -0.0000 | 0.0 | 0.0065 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 800 um | OFA, variant: patent WD behind coverslip | 0.3042 +- 0.0015 | 0.3049 +- 0.0007 | +0.0007 | 0.4 | 0.0064 (sigma) | variant, pass |
| no_fresnel, l_s 73.43 um, depth 1000 um | escape fraction | 0.6525 +- 0.0015 | 0.6530 +- 0.0005 | +0.0005 | 0.3 | 0.0064 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 1000 um | inside NA 0.95 cone | 0.3812 +- 0.0015 | 0.3829 +- 0.0005 | +0.0017 | 1.0 | 0.0065 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 1000 um | OFA, in focus (O4.4 mm at front vertex) | 0.3024 +- 0.0015 | 0.3032 +- 0.0006 | +0.0008 | 0.5 | 0.0062 (sigma) | pass |
| no_fresnel, l_s 73.43 um, depth 1000 um | OFA, variant: patent WD behind coverslip | 0.2936 +- 0.0014 | 0.2940 +- 0.0005 | +0.0004 | 0.3 | 0.0061 (sigma) | variant, pass |
| no_fresnel, l_s 97.9 um, depth 0 um | escape fraction | 0.8525 +- 0.0011 | 0.8525 +- 0.0004 | -0.0000 | 0.0 | 0.0050 (floor) | pass |
| no_fresnel, l_s 97.9 um, depth 0 um | inside NA 0.95 cone | 0.2931 +- 0.0014 | 0.2931 +- 0.0005 | -0.0000 | 0.0 | 0.0061 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 0 um | OFA, in focus (O4.4 mm at front vertex) | 0.2331 +- 0.0013 | 0.2331 +- 0.0005 | +0.0000 | 0.0 | 0.0057 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 0 um | OFA, variant: patent WD behind coverslip | 0.2233 +- 0.0013 | 0.2234 +- 0.0005 | +0.0001 | 0.0 | 0.0056 (sigma) | variant, pass |
| no_fresnel, l_s 97.9 um, depth 100 um | escape fraction | 0.8115 +- 0.0012 | 0.8126 +- 0.0006 | +0.0011 | 0.8 | 0.0054 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 100 um | inside NA 0.95 cone | 0.3464 +- 0.0015 | 0.3473 +- 0.0005 | +0.0009 | 0.5 | 0.0064 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 100 um | OFA, in focus (O4.4 mm at front vertex) | 0.2686 +- 0.0014 | 0.2682 +- 0.0005 | -0.0004 | 0.3 | 0.0059 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 100 um | OFA, variant: patent WD behind coverslip | 0.2571 +- 0.0014 | 0.2575 +- 0.0005 | +0.0004 | 0.3 | 0.0059 (sigma) | variant, pass |
| no_fresnel, l_s 97.9 um, depth 200 um | escape fraction | 0.7844 +- 0.0013 | 0.7863 +- 0.0005 | +0.0019 | 1.4 | 0.0055 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 200 um | inside NA 0.95 cone | 0.3717 +- 0.0015 | 0.3714 +- 0.0005 | -0.0003 | 0.2 | 0.0065 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 200 um | OFA, in focus (O4.4 mm at front vertex) | 0.2824 +- 0.0014 | 0.2827 +- 0.0005 | +0.0003 | 0.2 | 0.0060 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 200 um | OFA, variant: patent WD behind coverslip | 0.2707 +- 0.0014 | 0.2715 +- 0.0005 | +0.0008 | 0.5 | 0.0060 (sigma) | variant, pass |
| no_fresnel, l_s 97.9 um, depth 400 um | escape fraction | 0.7409 +- 0.0014 | 0.7407 +- 0.0006 | -0.0002 | 0.1 | 0.0060 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 400 um | inside NA 0.95 cone | 0.3886 +- 0.0015 | 0.3910 +- 0.0005 | +0.0025 | 1.5 | 0.0065 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 400 um | OFA, in focus (O4.4 mm at front vertex) | 0.2894 +- 0.0014 | 0.2913 +- 0.0005 | +0.0019 | 1.3 | 0.0061 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 400 um | OFA, variant: patent WD behind coverslip | 0.2785 +- 0.0014 | 0.2805 +- 0.0005 | +0.0021 | 1.4 | 0.0060 (sigma) | variant, pass |
| no_fresnel, l_s 97.9 um, depth 600 um | escape fraction | 0.6990 +- 0.0015 | 0.7008 +- 0.0005 | +0.0018 | 1.2 | 0.0062 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 600 um | inside NA 0.95 cone | 0.3866 +- 0.0015 | 0.3900 +- 0.0005 | +0.0034 | 2.1 | 0.0065 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 600 um | OFA, in focus (O4.4 mm at front vertex) | 0.2881 +- 0.0014 | 0.2900 +- 0.0005 | +0.0019 | 1.3 | 0.0061 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 600 um | OFA, variant: patent WD behind coverslip | 0.2783 +- 0.0014 | 0.2800 +- 0.0005 | +0.0016 | 1.1 | 0.0060 (sigma) | variant, pass |
| no_fresnel, l_s 97.9 um, depth 800 um | escape fraction | 0.6606 +- 0.0015 | 0.6633 +- 0.0005 | +0.0026 | 1.7 | 0.0064 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 800 um | inside NA 0.95 cone | 0.3782 +- 0.0015 | 0.3796 +- 0.0005 | +0.0014 | 0.9 | 0.0065 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 800 um | OFA, in focus (O4.4 mm at front vertex) | 0.2817 +- 0.0014 | 0.2834 +- 0.0006 | +0.0017 | 1.1 | 0.0061 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 800 um | OFA, variant: patent WD behind coverslip | 0.2727 +- 0.0014 | 0.2742 +- 0.0005 | +0.0014 | 1.0 | 0.0060 (sigma) | variant, pass |
| no_fresnel, l_s 97.9 um, depth 1000 um | escape fraction | 0.6233 +- 0.0015 | 0.6259 +- 0.0006 | +0.0027 | 1.6 | 0.0065 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 1000 um | inside NA 0.95 cone | 0.3618 +- 0.0015 | 0.3646 +- 0.0005 | +0.0028 | 1.7 | 0.0064 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 1000 um | OFA, in focus (O4.4 mm at front vertex) | 0.2725 +- 0.0014 | 0.2747 +- 0.0005 | +0.0022 | 1.4 | 0.0060 (sigma) | pass |
| no_fresnel, l_s 97.9 um, depth 1000 um | OFA, variant: patent WD behind coverslip | 0.2642 +- 0.0014 | 0.2661 +- 0.0005 | +0.0019 | 1.3 | 0.0059 (sigma) | variant, pass |

## Distributions (KS distance D between the CDFs)

| point | quantity | D | tolerance | median Zemax / RayCrafter | p90 Zemax / RayCrafter | verdict |
|---|---|---|---|---|---|---|
| fresnel, l_s 48.95 um, depth 0 um | radius at tissue top (um) | 0.0013 (at 350) | 0.0200 (floor) | 119 / 118 | 2114 / 2121 | pass |
| fresnel, l_s 48.95 um, depth 0 um | polar angle in water (deg) | 0.0024 (at 44.09) | 0.0200 (floor) | 51.31 / 51.24 | 76.09 / 76.05 | pass |
| fresnel, l_s 48.95 um, depth 100 um | radius at tissue top (um) | 0.0040 (at 1410) | 0.0200 (floor) | 460 / 459 | 2487 / 2483 | pass |
| fresnel, l_s 48.95 um, depth 100 um | polar angle in water (deg) | 0.0045 (at 44.43) | 0.0200 (floor) | 45.11 / 45.33 | 68.44 / 68.46 | pass |
| fresnel, l_s 48.95 um, depth 200 um | radius at tissue top (um) | 0.0022 (at 838.5) | 0.0200 (floor) | 667.5 / 669 | 2733 / 2740 | pass |
| fresnel, l_s 48.95 um, depth 200 um | polar angle in water (deg) | 0.0044 (at 35.1) | 0.0200 (floor) | 42.77 / 42.87 | 66.68 / 66.68 | pass |
| fresnel, l_s 48.95 um, depth 400 um | radius at tissue top (um) | 0.0026 (at 563) | 0.0200 (floor) | 980 / 977.5 | 3081 / 3094 | pass |
| fresnel, l_s 48.95 um, depth 400 um | polar angle in water (deg) | 0.0016 (at 67.44) | 0.0200 (floor) | 40.91 / 40.91 | 65.63 / 65.5 | pass |
| fresnel, l_s 48.95 um, depth 600 um | radius at tissue top (um) | 0.0066 (at 1190) | 0.0200 (floor) | 1228 / 1212 | 3356 / 3348 | pass |
| fresnel, l_s 48.95 um, depth 600 um | polar angle in water (deg) | 0.0026 (at 18.25) | 0.0200 (floor) | 40.32 / 40.32 | 65.24 / 65.29 | pass |
| fresnel, l_s 48.95 um, depth 800 um | radius at tissue top (um) | 0.0042 (at 1225) | 0.0200 (floor) | 1410 / 1416 | 3544 / 3555 | pass |
| fresnel, l_s 48.95 um, depth 800 um | polar angle in water (deg) | 0.0025 (at 54.7) | 0.0200 (floor) | 40.06 / 39.99 | 65.07 / 65.08 | pass |
| fresnel, l_s 48.95 um, depth 1000 um | radius at tissue top (um) | 0.0021 (at 1332) | 0.0200 (floor) | 1590 / 1590 | 3722 / 3724 | pass |
| fresnel, l_s 48.95 um, depth 1000 um | polar angle in water (deg) | 0.0031 (at 45.82) | 0.0200 (floor) | 39.94 / 39.94 | 65.01 / 65.12 | pass |
| fresnel, l_s 73.43 um, depth 0 um | radius at tissue top (um) | 0.0030 (at 617.5) | 0.0200 (floor) | 95 / 93.5 | 2543 / 2538 | pass |
| fresnel, l_s 73.43 um, depth 0 um | polar angle in water (deg) | 0.0013 (at 32.61) | 0.0200 (floor) | 51.82 / 51.8 | 76.38 / 76.4 | pass |
| fresnel, l_s 73.43 um, depth 100 um | radius at tissue top (um) | 0.0044 (at 1196) | 0.0200 (floor) | 466 / 469.5 | 2814 / 2830 | pass |
| fresnel, l_s 73.43 um, depth 100 um | polar angle in water (deg) | 0.0016 (at 53.03) | 0.0200 (floor) | 46.96 / 46.93 | 69.77 / 69.73 | pass |
| fresnel, l_s 73.43 um, depth 200 um | radius at tissue top (um) | 0.0026 (at 460) | 0.0200 (floor) | 703.5 / 700 | 3016 / 3030 | pass |
| fresnel, l_s 73.43 um, depth 200 um | polar angle in water (deg) | 0.0032 (at 67.73) | 0.0200 (floor) | 44.48 / 44.56 | 67.97 / 67.72 | pass |
| fresnel, l_s 73.43 um, depth 400 um | radius at tissue top (um) | 0.0035 (at 771) | 0.0200 (floor) | 1028 / 1032 | 3332 / 3340 | pass |
| fresnel, l_s 73.43 um, depth 400 um | polar angle in water (deg) | 0.0045 (at 59.51) | 0.0200 (floor) | 42.05 / 42.05 | 66.03 / 66.13 | pass |
| fresnel, l_s 73.43 um, depth 600 um | radius at tissue top (um) | 0.0031 (at 2486) | 0.0200 (floor) | 1284 / 1281 | 3552 / 3572 | pass |
| fresnel, l_s 73.43 um, depth 600 um | polar angle in water (deg) | 0.0021 (at 23.21) | 0.0200 (floor) | 40.96 / 40.98 | 65.49 / 65.57 | pass |
| fresnel, l_s 73.43 um, depth 800 um | radius at tissue top (um) | 0.0039 (at 1030) | 0.0200 (floor) | 1492 / 1487 | 3730 / 3730 | pass |
| fresnel, l_s 73.43 um, depth 800 um | polar angle in water (deg) | 0.0031 (at 32.99) | 0.0200 (floor) | 40.44 / 40.4 | 65.19 / 65.29 | pass |
| fresnel, l_s 73.43 um, depth 1000 um | radius at tissue top (um) | 0.0031 (at 2203) | 0.0200 (floor) | 1658 / 1661 | 3848 / 3872 | pass |
| fresnel, l_s 73.43 um, depth 1000 um | polar angle in water (deg) | 0.0033 (at 17.29) | 0.0200 (floor) | 40.12 / 40.09 | 65.09 / 65.16 | pass |
| fresnel, l_s 97.9 um, depth 0 um | radius at tissue top (um) | 0.0022 (at 2608) | 0.0200 (floor) | 65 / 65 | 2822 / 2800 | pass |
| fresnel, l_s 97.9 um, depth 0 um | polar angle in water (deg) | 0.0022 (at 39.01) | 0.0200 (floor) | 52.29 / 52.28 | 76.71 / 76.69 | pass |
| fresnel, l_s 97.9 um, depth 100 um | radius at tissue top (um) | 0.0020 (at 104.5) | 0.0200 (floor) | 449 / 448 | 3056 / 3055 | pass |
| fresnel, l_s 97.9 um, depth 100 um | polar angle in water (deg) | 0.0014 (at 41.03) | 0.0200 (floor) | 48.22 / 48.18 | 70.83 / 70.86 | pass |
| fresnel, l_s 97.9 um, depth 200 um | radius at tissue top (um) | 0.0034 (at 213.5) | 0.0200 (floor) | 692.5 / 693 | 3260 / 3242 | pass |
| fresnel, l_s 97.9 um, depth 200 um | polar angle in water (deg) | 0.0032 (at 47.93) | 0.0200 (floor) | 45.98 / 45.89 | 68.65 / 68.68 | pass |
| fresnel, l_s 97.9 um, depth 400 um | radius at tissue top (um) | 0.0023 (at 308) | 0.0200 (floor) | 1042 / 1046 | 3513 / 3510 | pass |
| fresnel, l_s 97.9 um, depth 400 um | polar angle in water (deg) | 0.0040 (at 35.38) | 0.0200 (floor) | 43.16 / 43.16 | 66.7 / 66.74 | pass |
| fresnel, l_s 97.9 um, depth 600 um | radius at tissue top (um) | 0.0045 (at 2493) | 0.0200 (floor) | 1318 / 1308 | 3728 / 3700 | pass |
| fresnel, l_s 97.9 um, depth 600 um | polar angle in water (deg) | 0.0048 (at 36.45) | 0.0200 (floor) | 41.94 / 41.78 | 66.07 / 65.95 | pass |
| fresnel, l_s 97.9 um, depth 800 um | radius at tissue top (um) | 0.0036 (at 2999) | 0.0200 (floor) | 1517 / 1524 | 3856 / 3874 | pass |
| fresnel, l_s 97.9 um, depth 800 um | polar angle in water (deg) | 0.0045 (at 62.33) | 0.0200 (floor) | 41.04 / 41.01 | 65.13 / 65.49 | pass |
| fresnel, l_s 97.9 um, depth 1000 um | radius at tissue top (um) | 0.0039 (at 2561) | 0.0200 (floor) | 1702 / 1702 | 3988 / 3987 | pass |
| fresnel, l_s 97.9 um, depth 1000 um | polar angle in water (deg) | 0.0036 (at 25.54) | 0.0200 (floor) | 40.46 / 40.45 | 65.12 / 65.21 | pass |
| no_fresnel, l_s 48.95 um, depth 0 um | radius at tissue top (um) | 0.0017 (at 153.5) | 0.0200 (floor) | 56 / 56 | 1860 / 1862 | pass |
| no_fresnel, l_s 48.95 um, depth 0 um | polar angle in water (deg) | 0.0027 (at 28.31) | 0.0200 (floor) | 54.75 / 54.8 | 81.13 / 81.11 | pass |
| no_fresnel, l_s 48.95 um, depth 100 um | radius at tissue top (um) | 0.0026 (at 486.5) | 0.0200 (floor) | 429 / 425 | 2394 / 2402 | pass |
| no_fresnel, l_s 48.95 um, depth 100 um | polar angle in water (deg) | 0.0027 (at 42.84) | 0.0200 (floor) | 46.23 / 46.23 | 70.14 / 70.15 | pass |
| no_fresnel, l_s 48.95 um, depth 200 um | radius at tissue top (um) | 0.0017 (at 386.5) | 0.0200 (floor) | 643.5 / 642.5 | 2686 / 2675 | pass |
| no_fresnel, l_s 48.95 um, depth 200 um | polar angle in water (deg) | 0.0042 (at 39.77) | 0.0200 (floor) | 43.71 / 43.55 | 68.26 / 68.24 | pass |
| no_fresnel, l_s 48.95 um, depth 400 um | radius at tissue top (um) | 0.0036 (at 660.5) | 0.0200 (floor) | 964 / 956 | 3064 / 3054 | pass |
| no_fresnel, l_s 48.95 um, depth 400 um | polar angle in water (deg) | 0.0023 (at 26.46) | 0.0200 (floor) | 41.51 / 41.47 | 67.09 / 67.07 | pass |
| no_fresnel, l_s 48.95 um, depth 600 um | radius at tissue top (um) | 0.0022 (at 716) | 0.0200 (floor) | 1196 / 1197 | 3321 / 3320 | pass |
| no_fresnel, l_s 48.95 um, depth 600 um | polar angle in water (deg) | 0.0032 (at 37.71) | 0.0200 (floor) | 40.76 / 40.91 | 66.82 / 66.83 | pass |
| no_fresnel, l_s 48.95 um, depth 800 um | radius at tissue top (um) | 0.0024 (at 756.5) | 0.0200 (floor) | 1398 / 1398 | 3525 / 3530 | pass |
| no_fresnel, l_s 48.95 um, depth 800 um | polar angle in water (deg) | 0.0029 (at 51.3) | 0.0200 (floor) | 40.44 / 40.53 | 66.52 / 66.67 | pass |
| no_fresnel, l_s 48.95 um, depth 1000 um | radius at tissue top (um) | 0.0022 (at 1100) | 0.0200 (floor) | 1572 / 1574 | 3692 / 3691 | pass |
| no_fresnel, l_s 48.95 um, depth 1000 um | polar angle in water (deg) | 0.0032 (at 34.71) | 0.0200 (floor) | 40.64 / 40.51 | 66.68 / 66.63 | pass |
| no_fresnel, l_s 73.43 um, depth 0 um | radius at tissue top (um) | 0.0018 (at 839.5) | 0.0200 (floor) | 54.5 / 54.5 | 2248 / 2246 | pass |
| no_fresnel, l_s 73.43 um, depth 0 um | polar angle in water (deg) | 0.0028 (at 40.06) | 0.0200 (floor) | 55.6 / 55.47 | 81.51 / 81.52 | pass |
| no_fresnel, l_s 73.43 um, depth 100 um | radius at tissue top (um) | 0.0036 (at 283) | 0.0200 (floor) | 427.5 / 429.5 | 2716 / 2728 | pass |
| no_fresnel, l_s 73.43 um, depth 100 um | polar angle in water (deg) | 0.0029 (at 55.43) | 0.0200 (floor) | 48.18 / 48.1 | 71.75 / 71.67 | pass |
| no_fresnel, l_s 73.43 um, depth 200 um | radius at tissue top (um) | 0.0039 (at 1542) | 0.0200 (floor) | 666 / 668.5 | 3000 / 2974 | pass |
| no_fresnel, l_s 73.43 um, depth 200 um | polar angle in water (deg) | 0.0023 (at 65.26) | 0.0200 (floor) | 45.33 / 45.36 | 69.48 / 69.44 | pass |
| no_fresnel, l_s 73.43 um, depth 400 um | radius at tissue top (um) | 0.0029 (at 401) | 0.0200 (floor) | 1013 / 1007 | 3279 / 3291 | pass |
| no_fresnel, l_s 73.43 um, depth 400 um | polar angle in water (deg) | 0.0019 (at 46.94) | 0.0200 (floor) | 42.67 / 42.64 | 67.74 / 67.68 | pass |
| no_fresnel, l_s 73.43 um, depth 600 um | radius at tissue top (um) | 0.0057 (at 1188) | 0.0200 (floor) | 1276 / 1261 | 3530 / 3525 | pass |
| no_fresnel, l_s 73.43 um, depth 600 um | polar angle in water (deg) | 0.0023 (at 44.22) | 0.0200 (floor) | 41.46 / 41.55 | 66.98 / 67.1 | pass |
| no_fresnel, l_s 73.43 um, depth 800 um | radius at tissue top (um) | 0.0027 (at 842.5) | 0.0200 (floor) | 1470 / 1466 | 3708 / 3706 | pass |
| no_fresnel, l_s 73.43 um, depth 800 um | polar angle in water (deg) | 0.0019 (at 31.49) | 0.0200 (floor) | 40.96 / 40.92 | 66.7 / 66.79 | pass |
| no_fresnel, l_s 73.43 um, depth 1000 um | radius at tissue top (um) | 0.0024 (at 677.5) | 0.0200 (floor) | 1650 / 1646 | 3862 / 3860 | pass |
| no_fresnel, l_s 73.43 um, depth 1000 um | polar angle in water (deg) | 0.0033 (at 39.96) | 0.0200 (floor) | 40.84 / 40.68 | 66.55 / 66.66 | pass |
| no_fresnel, l_s 97.9 um, depth 0 um | radius at tissue top (um) | 0.0019 (at 2318) | 0.0200 (floor) | 53 / 53 | 2474 / 2492 | pass |
| no_fresnel, l_s 97.9 um, depth 0 um | polar angle in water (deg) | 0.0014 (at 26.33) | 0.0200 (floor) | 56.02 / 56.06 | 81.87 / 81.82 | pass |
| no_fresnel, l_s 97.9 um, depth 100 um | radius at tissue top (um) | 0.0023 (at 106.5) | 0.0200 (floor) | 410.5 / 414 | 2909 / 2933 | pass |
| no_fresnel, l_s 97.9 um, depth 100 um | polar angle in water (deg) | 0.0032 (at 50.99) | 0.0200 (floor) | 49.59 / 49.52 | 72.86 / 72.8 | pass |
| no_fresnel, l_s 97.9 um, depth 200 um | radius at tissue top (um) | 0.0031 (at 1068) | 0.0200 (floor) | 664.5 / 664.5 | 3174 / 3160 | pass |
| no_fresnel, l_s 97.9 um, depth 200 um | polar angle in water (deg) | 0.0023 (at 46.08) | 0.0200 (floor) | 46.74 / 46.83 | 70.44 / 70.4 | pass |
| no_fresnel, l_s 97.9 um, depth 400 um | radius at tissue top (um) | 0.0036 (at 1914) | 0.0200 (floor) | 1022 / 1022 | 3462 / 3454 | pass |
| no_fresnel, l_s 97.9 um, depth 400 um | polar angle in water (deg) | 0.0040 (at 43.37) | 0.0200 (floor) | 44.02 / 43.84 | 68.4 / 68.38 | pass |
| no_fresnel, l_s 97.9 um, depth 600 um | radius at tissue top (um) | 0.0051 (at 1311) | 0.0200 (floor) | 1303 / 1287 | 3670 / 3668 | pass |
| no_fresnel, l_s 97.9 um, depth 600 um | polar angle in water (deg) | 0.0038 (at 49.22) | 0.0200 (floor) | 42.51 / 42.34 | 67.54 / 67.45 | pass |
| no_fresnel, l_s 97.9 um, depth 800 um | radius at tissue top (um) | 0.0027 (at 3121) | 0.0200 (floor) | 1506 / 1508 | 3825 / 3840 | pass |
| no_fresnel, l_s 97.9 um, depth 800 um | polar angle in water (deg) | 0.0044 (at 66.99) | 0.0200 (floor) | 41.49 / 41.5 | 66.71 / 67.11 | pass |
| no_fresnel, l_s 97.9 um, depth 1000 um | radius at tissue top (um) | 0.0046 (at 1296) | 0.0200 (floor) | 1695 / 1685 | 3952 / 3964 | pass |
| no_fresnel, l_s 97.9 um, depth 1000 um | polar angle in water (deg) | 0.0043 (at 36.35) | 0.0200 (floor) | 41.05 / 40.93 | 66.7 / 66.72 | pass |

## Zemax-side differences (stated, not copied; Rob decides)

- fresnel mode only: each Zemax ray has a definite random polarisation, RayCrafter uses the s/p mean at each face (equal in expectation); N-BK7 absorbs about 2e-4 per mm in OpticStudio, RayCrafter's coverslip absorbs nothing.
- OpticStudio cuts a ray at 4000 intersections (a bulk scatter counts as one); the share of power this affects is in each run's meta.json and shown as a warning when above 1 %.
- Edge footprint: RayCrafter counts photons that leave the tissue top near the box edge. In Zemax those leave through the coverslip's side (0.02 to 0.09 % of emitted) or miss the 10 mm detector (0.03 to 0.13 %; the reviewer's estimate from RayCrafter's rays).

## What this comparison can and cannot see

- The floors set every tolerance on the planned grid: the escape fraction is at least about 0.6, so the KS limit D_4sigma is about 0.013 on the quick grid and 0.004 on the full grid (the floor is 0.02), and 4 x SE of a fraction is about 0.8 points on quick and below the 0.5-point floor on full. Noise alone fails nothing; a real difference has to exceed the floors. Reviewer's checks of what that detects (RayCrafter against itself, 200 000 photons): radius scaled by 5 % gives D = 0.018 at depth 400 (passes) and 0.041 at depth 0 (fails); polar angle shifted by 1 degree gives D = 0.020 (borderline) and by 2 degrees 0.037 (fails); g from 0.9254 to 0.90 moves the escape fraction by 1.8 to 3 points (caught) but the radius D only to 0.017 to 0.021; l_s changed by 10 % moves the escape fraction by 0.8 to 1.3 points (caught) and the radius D by less than 0.008.
- In this stack (tissue 1.335, water 1.33588, N-BK7 1.52016) nothing is totally internally reflected, so Z1 does not test RayCrafter's total-internal-reflection branch in either mode (a point for Z2 and Z3).

<details><summary>More detail: what is compared</summary>

Zemax rows are the segments that hit the detector in the water, 0.02 mm above the coverslip. RayCrafter's escaped photons are carried through the coverslip and water (Snell's law, straight rays) to the same plane. Radius is taken at the tissue top by carrying the Zemax rays back the same way. Angles are in the water, where Zemax records them. The OFA is the share crossing a O4.4 mm disc at the objective's front vertex, the rays straight through the water. The objective is in focus on the emitter, as in the WP5 reproduction: the water gap above the coverslip is 1.9694 mm at depth 0 (read from `reproduction/results/`) less depth x n_water / n_tissue (here 1.9694 mm for the first point). The labelled variant uses the patent's 2.05 mm at depth 0 with the same shift. The plan's NA 0.95 cone is `n sin(theta) <= 0.95` in the water. The error of a Zemax fraction is the spread of its per-ray power; RayCrafter's is the larger of the binomial and the replicate error. Distributions are binned (0.5 um, 0.01 degree), so D is the largest difference at the bin edges, short of the exact KS distance by at most the largest bin's share of either sample.

</details>
