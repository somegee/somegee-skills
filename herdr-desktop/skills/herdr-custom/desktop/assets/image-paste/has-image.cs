using System;
using System.Windows.Forms;

static class HasImage
{
    [STAThread]
    static int Main()
    {
        try { return Clipboard.ContainsImage() ? 0 : 2; }
        catch (Exception error)
        {
            Console.Error.WriteLine(error.Message);
            return 1;
        }
    }
}
