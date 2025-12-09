using System;
using System.Windows;

namespace FreqtradeGui
{
    /// <summary>
    /// Interaction logic for App.xaml
    /// </summary>
    public partial class App : Application
    {
        protected override void OnStartup(StartupEventArgs e)
        {
            base.OnStartup(e);
            
            // Create the main window
            var mainWindow = new MainWindow();
            mainWindow.Show();
        }
    }
}