/* host build stub */
void HostOutp( int port, int value );
int  HostInp( int port );
#define outp( p, v ) HostOutp( p, v )
#define inp( p )     HostInp( p )
