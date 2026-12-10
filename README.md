[![Build Status](https://travis-ci.org/karolyi/py3-ecrterm.svg?branch=master)](https://travis-ci.org/karolyi/py3-ecrterm)

ecrterm
=======

Python ZVT 700 interface (electronic cash registers)

Fake terminal
-------------

For development and tests, `ECR` can use an in-process fake terminal:

```python
from ecrterm.ecr import ECR
from ecrterm.packets.types import ConfigByte

ecr = ECR(device='fake://terminal')
ecr.register(ConfigByte.DEFAULT)
```

The fake transport performs the normal ZVT packet and response flow without
opening a serial port or socket. It returns valid synthetic status, completion,
receipt and print data. Response values can be configured in the URI:

```python
ecr = ECR(
    device=(
        'fake://terminal?tid=12345678&receipt=0042&amount=1250'
        '&status=0&version=MY-FAKE-TERMINAL-1.0'
    )
)
```

