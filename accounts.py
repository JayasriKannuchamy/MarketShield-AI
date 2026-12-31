"""Explicit recovery for the three local demo accounts."""
import sys
from server import setup

if __name__=='__main__':
    if sys.argv[1:]!=['--reset']:
        sys.exit('Use --reset to replace all demo passwords and restore the default roles.')
    for name,password in setup(reset=True).items():
        print(f'{name:10} {password}')
